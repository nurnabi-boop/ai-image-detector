#!/usr/bin/env python3
"""Break a reference down frame by frame and pair every sound with the motion it lands on.

Usage:
  python3 breakdown.py ref.mp4 --out work/refA [--fps 10] [--role motion,sound] [--transcribe]

Writes into --out:
  frames/             one PNG per sampled frame (t_00012.40.png), 640 px wide
  sheets/sheet_NN.jpg contact sheets, 10 frames per row, one row per second, timestamped
  motion.csv          per-frame motion energy, cut flag and on-screen change type
  sounds.csv          every sound event: start, peak, end, loudness, type guess, centroid
  events.csv          the sound-to-motion map: each sound with the visual event it lands on
  spectrogram.png     spectrogram with sound events and cuts marked
  timeline.png        motion energy and loudness on one time axis, cuts and sounds marked
  breakdown.json      all of the above plus a summary (densities, what sound goes with what move)
  breakdown.md        a readable breakdown to finish by eye and paste into the style card

The sound "type" is a measured guess (hit, sub, whoosh, riser, click, tick, swell, tonal, speech).
Always confirm by listening and looking at the frames before relying on it.
Needs ffmpeg, numpy, Pillow. Optional: faster-whisper (--transcribe).
"""
import argparse, csv, json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

SR = 22050


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **kw)


def probe(path):
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", path], text=True)
    info = json.loads(r.stdout or "{}")
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    num, den = (v.get("r_frame_rate", "30/1").split("/") + ["1"])[:2]
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return dur, int(v.get("width", 0)), int(v.get("height", 0)), fps, has_audio


# ---------- picture ----------

def read_frames(path, fps, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"fps={fps},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def classify_change(prev, cur):
    """Name what changed between two small grey frames."""
    d = np.abs(cur - prev)
    mean = d.mean() / 255
    if mean < 0.004:
        return "still", mean
    hist_a = np.histogram(prev, 32, (0, 255))[0]
    hist_b = np.histogram(cur, 32, (0, 255))[0]
    hd = np.abs(hist_a - hist_b).sum() / max(1, hist_a.sum()) / 2
    if hd > 0.45 and mean > 0.12:
        return "cut", mean
    bp, bc = prev.mean(), cur.mean()
    if abs(bc - bp) > 20 and hd > 0.25:
        return ("fade-up" if bc > bp else "fade-down"), mean
    # where is the change? centre vs edges -> zoom or scale; one side -> slide or wipe
    h, w = d.shape
    cy, cx = slice(h // 4, 3 * h // 4), slice(w // 4, 3 * w // 4)
    centre = d[cy, cx].mean()
    edges = (d.sum() - d[cy, cx].sum()) / max(1, d.size - d[cy, cx].size)
    left, right = d[:, : w // 3].mean(), d[:, 2 * w // 3:].mean()
    top, bottom = d[: h // 3].mean(), d[2 * h // 3:].mean()
    small = (d > 40).mean()
    if small < 0.06:
        return "text-or-element", mean
    if max(left, right) > 2.2 * max(1, min(left, right)):
        return "slide-or-wipe-x", mean
    if max(top, bottom) > 2.2 * max(1, min(top, bottom)):
        return "slide-or-wipe-y", mean
    if edges > 1.4 * max(1, centre):
        return "zoom-or-scale", mean
    return "camera-move", mean


def picture(path, out, fps, dur, W, H):
    os.makedirs(os.path.join(out, "frames"), exist_ok=True)
    os.makedirs(os.path.join(out, "sheets"), exist_ok=True)
    fw = 640
    fh = max(2, int(round(fw * H / max(W, 1) / 2)) * 2) if W else 360
    rows, prev, thumbs = [], None, []
    for i, f in enumerate(read_frames(path, fps, fw, fh)):
        t = round(i / fps, 2)
        Image.fromarray(f).save(os.path.join(out, "frames", f"t_{t:08.2f}.png"))
        g = np.asarray(Image.fromarray(f).convert("L").resize((96, max(2, int(96 * fh / fw)))), np.float32)
        kind, energy = ("start", 0.0) if prev is None else classify_change(prev, g)
        rows.append({"t": t, "energy": round(float(energy), 4), "change": kind, "cut": int(kind == "cut")})
        prev = g
        thumbs.append((t, Image.fromarray(f).resize((192, max(2, int(192 * fh / fw))))))
    # sheets: one row per second
    per_row = max(1, int(round(fps)))
    rows_per_sheet = 12
    th = thumbs[0][1].height if thumbs else 108
    for s in range(0, len(thumbs), per_row * rows_per_sheet):
        chunk = thumbs[s: s + per_row * rows_per_sheet]
        nrows = (len(chunk) + per_row - 1) // per_row
        sheet = Image.new("RGB", (per_row * 192, nrows * (th + 16)), (12, 12, 12))
        d = ImageDraw.Draw(sheet)
        for k, (t, im) in enumerate(chunk):
            x, y = (k % per_row) * 192, (k // per_row) * (th + 16)
            sheet.paste(im, (x, y + 16))
            ch = rows[s + k]["change"]
            d.text((x + 3, y + 2), f"{t:.2f}s {'' if ch in ('still', 'start') else ch}", fill=(255, 80, 80) if ch == "cut" else (220, 220, 220))
        sheet.save(os.path.join(out, "sheets", f"sheet_{s // (per_row * rows_per_sheet):02d}.jpg"), quality=88)
    return rows


# ---------- sound ----------

def read_audio(path):
    r = run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"])
    return np.frombuffer(r.stdout, np.float32)


def stft(a, n=1024, hop=256):
    if len(a) < n:
        a = np.pad(a, (0, n - len(a)))
    win = np.hanning(n).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(a, n)[::hop] * win
    return np.abs(np.fft.rfft(frames, axis=1)), hop


def sound_events(a):
    S, hop = stft(a)
    freqs = np.fft.rfftfreq(1024, 1 / SR)
    power = (S ** 2).sum(1) + 1e-12
    db = 10 * np.log10(power)
    db -= db.max()
    flux = np.maximum(0, np.diff(np.log1p(S), axis=0)).sum(1)
    flux = np.concatenate([[0], flux])
    thr = np.median(flux) + 2.5 * (np.percentile(flux, 90) - np.median(flux) + 1e-9)
    dt = hop / SR
    onsets, last = [], -1e9
    for i in range(1, len(flux) - 1):
        if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1] and db[i] > -45 and (i - last) * dt > 0.08:
            if i >= 3 and db[i] < db[i - 3] + 2.5 and onsets:
                continue  # no real rise in level: a tail or a wobble, not a new sound
            if onsets and (i - last) * dt < 0.8:
                seg = db[last:i + 1]
                # still the same sound: it never fell 6 dB below its own peak since the last onset
                if seg.max() - seg[int(np.argmax(seg)):].min() < 6 and db[i] < seg.max() + 3:
                    continue
            onsets.append(i); last = i
    # risers/whooshes often have no sharp onset: find slow swells too
    smooth = np.convolve(db, np.ones(9) / 9, "same")
    slope = np.diff(smooth, prepend=smooth[0])
    i = 0
    while i < len(slope):
        if slope[i] > 0.35:
            j = i
            while j < len(slope) and slope[j] > 0.1:
                j += 1
            if (j - i) * dt > 0.25 and smooth[j - 1] > -35 and not any(abs(o - i) * dt < 0.15 for o in onsets):
                onsets.append(i)
            i = j
        i += 1
    onsets.sort()
    events = []
    for k, i in enumerate(onsets):
        nxt = onsets[k + 1] if k + 1 < len(onsets) else len(db)
        j = i
        peak = i
        while j < min(nxt, i + int(3 / dt)) and db[j] > db[peak] - 18:
            if db[j] > db[peak]:
                peak = j
            j += 1
        seg = S[i: max(j, i + 1)]
        spec = seg.mean(0)
        cen = float((spec * freqs).sum() / max(spec.sum(), 1e-9))
        low = float(spec[freqs < 150].sum() / max(spec.sum(), 1e-9))
        flat = float(np.exp(np.mean(np.log(spec + 1e-9))) / (np.mean(spec) + 1e-9))
        dur = (j - i) * dt
        rise = (peak - i) * dt
        # pitch movement for risers
        c0 = (S[i] * freqs).sum() / max(S[i].sum(), 1e-9)
        c1 = (S[max(j - 1, i)] * freqs).sum() / max(S[max(j - 1, i)].sum(), 1e-9)
        kind = guess_kind(dur, rise, cen, low, flat, c1 - c0)
        events.append({"start": round(i * dt, 3), "peak": round(peak * dt, 3), "end": round(j * dt, 3),
                       "dur": round(dur, 3), "level_db": round(float(db[peak]), 1), "centroid_hz": int(cen),
                       "low_share": round(low, 2), "noisiness": round(flat, 2), "type": kind})
    return events, S, dt


def guess_kind(dur, rise, cen, low, flat, sweep):
    if low > 0.45 and dur > 0.08:
        return "sub" if cen < 400 else "hit"
    if dur < 0.06:
        return "tick" if cen > 2500 else "click"
    if rise > 0.25 and sweep > 300:
        return "riser"
    if flat > 0.25 and dur >= 0.15:
        return "whoosh"
    if rise > 0.3:
        return "swell"
    if flat < 0.08 and dur > 0.3:
        return "tonal"
    if dur < 0.18:
        return "hit" if cen < 2000 else "click"
    return "texture"


# ---------- pairing ----------

def pair(sounds, motion, words, tol=0.12):
    vis = [m for m in motion if m["change"] not in ("still", "start")]
    out = []
    for s in sounds:
        anchor = s["peak"] if s["type"] in ("whoosh", "riser", "swell") else s["start"]
        best, bd = None, 9
        for m in vis:
            d = abs(m["t"] - anchor)
            if d < bd:
                best, bd = m, d
        word = None
        for w in words:
            if w["start"] - 0.05 <= s["start"] <= w["end"] + 0.05:
                word = w["word"]; break
        lands = best["change"] if best is not None and bd <= tol else ("speech" if word else "none")
        out.append({**s, "lands_on": lands, "visual_t": best["t"] if best is not None and bd <= tol else "",
                    "offset_ms": int(round((anchor - best["t"]) * 1000)) if best is not None and bd <= tol else "",
                    "word": word or ""})
    return out


def summary(events, motion, dur, words):
    by = {}
    for e in events:
        by.setdefault(e["lands_on"], {}).setdefault(e["type"], 0)
        by[e["lands_on"]][e["type"]] += 1
    rule = {k: max(v, key=v.get) for k, v in by.items()}
    cuts = [m["t"] for m in motion if m["cut"]]
    pre = [e["offset_ms"] for e in events if e["type"] in ("whoosh", "riser") and e["offset_ms"] != ""]
    return {
        "duration": round(dur, 2),
        "cuts": len(cuts), "cuts_per_10s": round(len(cuts) / max(dur, 1e-6) * 10, 1),
        "visual_changes_per_10s": round(sum(1 for m in motion if m["change"] not in ("still", "start")) / max(dur, 1e-6) * 10, 1),
        "sounds": len(events), "sounds_per_10s": round(len(events) / max(dur, 1e-6) * 10, 1),
        "sound_types": {t: sum(1 for e in events if e["type"] == t) for t in sorted({e["type"] for e in events})},
        "sound_for_motion": rule,
        "sound_for_motion_counts": by,
        "whoosh_peak_vs_move_ms_median": int(np.median(pre)) if pre else None,
        "synced_share": round(sum(1 for e in events if e["lands_on"] not in ("none",)) / max(1, len(events)), 2),
        "speech_words": len(words),
    }


# ---------- pictures of the audio ----------

def draw_spectrogram(S, dt, events, cuts, path):
    img = 20 * np.log10(S.T[:400] + 1e-6)
    img = np.clip((img - (img.max() - 70)) / 70, 0, 1)
    img = (img[::-1] * 255).astype(np.uint8)
    w = min(4000, img.shape[1])
    im = Image.fromarray(img).resize((w, 300)).convert("RGB")
    d = ImageDraw.Draw(im)
    sx = w / (S.shape[0] * dt)
    for c in cuts:
        d.line([(c * sx, 0), (c * sx, 300)], fill=(80, 160, 255), width=1)
    for e in events:
        x = e["start"] * sx
        d.line([(x, 0), (x, 12)], fill=(255, 60, 60), width=2)
        d.text((x + 2, 12), e["type"], fill=(255, 200, 200))
    im.save(path)


def draw_timeline(motion, events, dur, path):
    W, H = 1600, 260
    im = Image.new("RGB", (W, H), (14, 14, 14))
    d = ImageDraw.Draw(im)
    sx = W / max(dur, 1e-6)
    if motion:
        mx = max(m["energy"] for m in motion) or 1
        pts = [(m["t"] * sx, 120 - m["energy"] / mx * 100) for m in motion]
        d.line(pts, fill=(120, 200, 255), width=2)
        for m in motion:
            if m["cut"]:
                d.line([(m["t"] * sx, 10), (m["t"] * sx, 125)], fill=(80, 120, 255))
    for e in events:
        x = e["start"] * sx
        hgt = 100 * (1 + e["level_db"] / 45)
        d.line([(x, 250), (x, 250 - max(4, hgt))], fill=(255, 70, 70), width=2)
    for s in range(0, int(dur) + 1):
        d.text((s * sx + 2, 128), f"{s}s", fill=(140, 140, 140))
    d.text((6, 4), "motion energy (blue), cuts (dark blue)", fill=(180, 180, 180))
    d.text((6, 140), "sound events (red, height = loudness)", fill=(180, 180, 180))
    im.save(path)


def transcribe(path):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("faster-whisper not installed; skipping speech", file=sys.stderr)
        return []
    m = WhisperModel("base", compute_type="int8")
    segs, _ = m.transcribe(path, word_timestamps=True, vad_filter=True)
    return [{"word": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)} for s in segs for w in (s.words or [])]


def write_csv(path, rows):
    if not rows:
        open(path, "w").close(); return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", default="work/ref")
    ap.add_argument("--fps", type=float, default=10, help="frames per second to sample (8 to 10 is the sweet spot)")
    ap.add_argument("--role", default="", help="what to take from this reference: motion, sound, type, colour, logo-ending, pacing...")
    ap.add_argument("--transcribe", action="store_true", help="transcribe speech with faster-whisper")
    ap.add_argument("--words", help="use an existing words.json instead of transcribing")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    dur, W, H, vfps, has_audio = probe(args.video)
    if not dur:
        sys.exit("Could not read the video.")
    motion = picture(args.video, args.out, args.fps, dur, W, H)
    write_csv(os.path.join(args.out, "motion.csv"), motion)

    words = []
    if args.words:
        words = json.load(open(args.words))
        words = words.get("words", words) if isinstance(words, dict) else words
    elif args.transcribe and has_audio:
        words = transcribe(args.video)
        json.dump(words, open(os.path.join(args.out, "words.json"), "w"), indent=1)

    sounds, S, dt = ([], None, 0)
    if has_audio:
        a = read_audio(args.video)
        if len(a) > SR // 4:
            sounds, S, dt = sound_events(a)
            for e in sounds:
                if any(w["start"] - 0.05 <= e["start"] <= w["end"] + 0.05 for w in words) and e["type"] in ("texture", "tonal", "swell"):
                    e["type"] = "speech"
    events = pair(sounds, motion, words)
    write_csv(os.path.join(args.out, "sounds.csv"), sounds)
    write_csv(os.path.join(args.out, "events.csv"), events)
    cuts = [m["t"] for m in motion if m["cut"]]
    if S is not None:
        draw_spectrogram(S, dt, sounds, cuts, os.path.join(args.out, "spectrogram.png"))
    draw_timeline(motion, events, dur, os.path.join(args.out, "timeline.png"))

    summ = summary(events, motion, dur, words)
    data = {"source": os.path.abspath(args.video), "role": [r.strip() for r in args.role.split(",") if r.strip()],
            "size": [W, H], "fps": round(vfps, 3), "sample_fps": args.fps, "has_audio": has_audio,
            "summary": summ, "motion": motion, "sounds": sounds, "events": events, "words": words}
    json.dump(data, open(os.path.join(args.out, "breakdown.json"), "w"), indent=1)

    with open(os.path.join(args.out, "breakdown.md"), "w") as f:
        f.write(f"# Breakdown: {os.path.basename(args.video)}\n\n")
        if data["role"]:
            f.write(f"Take from this reference: **{', '.join(data['role'])}**\n\n")
        f.write(f"{W}x{H} at {vfps:.2f} fps, {dur:.2f} s, sampled at {args.fps} fps\n\n")
        f.write("## Numbers\n")
        for k in ("cuts_per_10s", "visual_changes_per_10s", "sounds_per_10s", "synced_share", "whoosh_peak_vs_move_ms_median"):
            f.write(f"- {k}: {summ[k]}\n")
        f.write(f"- sound types: {summ['sound_types']}\n\n")
        f.write("## Which sound goes with which move (measured)\n")
        for mv, kind in summ["sound_for_motion"].items():
            f.write(f"- {mv} -> {kind}  ({summ['sound_for_motion_counts'][mv]})\n")
        f.write("\n## Event list (fill the 'what you see' column from the sheets)\n\n| time | sound | lands on | offset ms | word | what you see |\n|---|---|---|---|---|---|\n")
        for e in events:
            f.write(f"| {e['start']:.2f} | {e['type']} ({e['level_db']} dB) | {e['lands_on']} | {e['offset_ms']} | {e['word']} | |\n")
        f.write("\n## Look at\n- sheets/ (one row per second, cuts in red)\n- timeline.png, spectrogram.png\n- frames/ for any moment you need full size\n")
    print(json.dumps(summ, indent=1))
    print(f"\nWrote {args.out}/breakdown.md, events.csv, sheets/, timeline.png" + (", spectrogram.png" if S is not None else ""))


if __name__ == "__main__":
    main()
