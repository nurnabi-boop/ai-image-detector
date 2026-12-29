#!/usr/bin/env python3
"""Cut the dead air out of a talking clip: pauses, breaths and long gaps.

Usage:
  python3 cut_silence.py talk.mp4 cut.mp4                  # default: tight but natural
  python3 cut_silence.py talk.mp4 cut.mp4 --gap 0.25 --pad 0.06 --db -32
  python3 cut_silence.py talk.mp4 cut.mp4 --dry            # only report what it would cut

Writes the cut video and cut.edl.json (kept ranges in source time), so captions
and B-roll can be mapped onto the new timeline with --map.
"""
import argparse, json, re, subprocess


def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                 "csv=p=0", path], capture_output=True, text=True).stdout.strip())


def silences(path, db, gap):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af",
                          f"silencedetect=noise={db}dB:d={gap}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    return list(zip(st, en + [None] * (len(st) - len(en))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--db", type=float, default=-34, help="silence threshold in dB")
    ap.add_argument("--gap", type=float, default=0.35, help="shortest pause to cut, seconds")
    ap.add_argument("--pad", type=float, default=0.08, help="breathing room kept around speech")
    ap.add_argument("--min-keep", type=float, default=0.25, help="drop kept pieces shorter than this")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--map", help="words.json to shift onto the new timeline (writes <name>.cut.json)")
    a = ap.parse_args()

    dur = duration(a.src)
    keep, t = [], 0.0
    for s, e in silences(a.src, a.db, a.gap):
        e = dur if e is None else e
        if s - t > 0:
            keep.append([max(0, t - a.pad if keep else 0), min(dur, s + a.pad)])
        t = e
    if t < dur:
        keep.append([max(0, t - a.pad), dur])
    merged = []
    for k in keep:
        if merged and k[0] <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], k[1])
        elif k[1] - k[0] >= a.min_keep:
            merged.append(k)
    kept = sum(e - s for s, e in merged)
    print(f"{dur:.1f}s -> {kept:.1f}s ({100 * (1 - kept / dur):.0f}% cut, {len(merged)} pieces)")
    edl = a.dst.rsplit(".", 1)[0] + ".edl.json"
    json.dump({"source": a.src, "keep": [[round(s, 3), round(e, 3)] for s, e in merged]}, open(edl, "w"), indent=1)
    if a.map:
        data = json.load(open(a.map)); words = data["words"] if isinstance(data, dict) else data
        out, off = [], 0.0
        for s, e in merged:
            for w in words:
                if s <= w["start"] < e:
                    out.append(dict(w, start=round(w["start"] - s + off, 3), end=round(min(w["end"], e) - s + off, 3)))
            off += e - s
        mp = a.map.rsplit(".", 1)[0] + ".cut.json"
        json.dump({"words": out}, open(mp, "w"), indent=1)
        print("Mapped words onto the cut:", mp)
    if a.dry:
        return
    parts, labels = [], []
    for i, (s, e) in enumerate(merged):
        parts.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS[v{i}];"
                     f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,"
                     f"afade=t=out:st={max(0, e - s - 0.012):.3f}:d=0.012[a{i}];")
        labels.append(f"[v{i}][a{i}]")
    fc = "".join(parts) + "".join(labels) + f"concat=n={len(merged)}:v=1:a=1[v][a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-filter_complex", fc, "-map", "[v]",
                    "-map", "[a]", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt",
                    "yuv420p", "-c:a", "aac", "-b:a", "192k", a.dst], check=True)
    print("Wrote", a.dst, "and", edl)


if __name__ == "__main__":
    main()
