#!/usr/bin/env python3
"""Check a finished video against the ProStyleLab quality bar before it goes out.

Usage: python3 qa.py final.mp4 [--size 1080x1920] [--lufs -14] [--sheet qa_sheet.jpg]

Checks resolution, frame rate, codec and pixel format, loudness and true peak,
black frames, frozen frames, silence gaps, duration, and the opening frame. Writes
a frame sheet (one frame every second, platform UI zones shaded) and prints a
PASS / WARN / FAIL line for each check.
"""
import argparse, json, re, subprocess, sys


def ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", *args], capture_output=True, text=True).stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--size", default=None, help="expected WxH, e.g. 1080x1920")
    ap.add_argument("--lufs", type=float, default=-14)
    ap.add_argument("--sheet", default=None)
    a = ap.parse_args()
    res = []
    add = lambda level, name, msg: res.append((level, name, msg))

    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate:format=duration",
                                   "-of", "json", a.video], capture_output=True, text=True).stdout)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    dur = float(j["format"]["duration"])
    if not v:
        sys.exit("FAIL  no video stream")
    W, H = v["width"], v["height"]
    n, d = v["r_frame_rate"].split("/"); fps = float(n) / float(d)
    exp = a.size or ("1080x1920" if H > W else "1920x1080" if W > H else "1080x1080")
    add("PASS" if f"{W}x{H}" == exp else "FAIL", "size", f"{W}x{H} (want {exp})")
    add("PASS" if 23.9 <= fps <= 60.1 else "WARN", "fps", f"{fps:.2f}")
    add("PASS" if v["codec_name"] == "h264" and v.get("pix_fmt") == "yuv420p" else "WARN", "codec",
        f"{v['codec_name']} {v.get('pix_fmt')} (h264 yuv420p plays everywhere)")
    add("PASS" if dur <= 180 else "WARN", "length", f"{dur:.1f}s")

    if au:
        log = ff(["-i", a.video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
        i = re.findall(r"I:\s+(-?[\d.]+) LUFS", log); tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
        if i:
            L = float(i[-1])
            add("PASS" if abs(L - a.lufs) <= 1.0 else "WARN" if abs(L - a.lufs) <= 3 else "FAIL", "loudness",
                f"{L} LUFS (want {a.lufs} ±1)")
        if tp:
            P = float(tp[-1]); add("PASS" if P <= -1.0 else "FAIL", "true peak", f"{P} dBFS (want ≤ -1)")
        sl = ff(["-i", a.video, "-vn", "-af", "silencedetect=noise=-45dB:d=1.2", "-f", "null", "-"])
        gaps = re.findall(r"silence_duration: ([\d.]+)", sl)
        add("PASS" if not gaps else "WARN", "silence", f"{len(gaps)} gaps over 1.2s" if gaps else "no dead air")
    else:
        add("WARN", "audio", "no audio track")

    bl = ff(["-i", a.video, "-vf", "blackdetect=d=0.15:pix_th=0.06", "-an", "-f", "null", "-"])
    blacks = [(float(s), float(e)) for s, e in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bl)]
    mid = [b for b in blacks if b[0] > 0.05 and b[1] < dur - 0.05]
    add("PASS" if not mid else "WARN", "black frames",
        "none" if not mid else ", ".join(f"{s:.2f}-{e:.2f}s" for s, e in mid[:5]))
    if blacks and blacks[0][0] <= 0.05:
        add("FAIL", "first frame", "opens on black: frame 1 must hook")
    fr = ff(["-i", a.video, "-vf", "freezedetect=n=0.002:d=1.5", "-an", "-f", "null", "-"])
    fz = re.findall(r"freeze_start: ([\d.]+)", fr)
    add("PASS" if not fz else "WARN", "frozen frames", "none" if not fz else f"{len(fz)} holds over 1.5s at {fz[:4]}")

    sheet = a.sheet or a.video.rsplit(".", 1)[0] + "_qa.jpg"
    cols = 8
    rows = max(1, int(dur) // cols + 1)
    tw = 180; th = int(tw * H / W)
    zone = (f"drawbox=x=0:y={int(th * 0.82)}:w={tw}:h={th}:color=red@0.18:t=fill,"
            f"drawbox=x={int(tw * 0.86)}:y={int(th * 0.45)}:w={tw}:h={int(th * 0.37)}:color=red@0.18:t=fill,") if H > W else ""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vf",
                    f"fps=1,scale={tw}:{th},{zone}tile={cols}x{rows}:padding=4:color=white", "-frames:v", "1",
                    sheet], check=False)

    order = {"FAIL": 0, "WARN": 1, "PASS": 2}
    for lvl, name, msg in sorted(res, key=lambda r: order[r[0]]):
        print(f"{lvl:5} {name:14} {msg}")
    print(f"Frame sheet: {sheet} (red = platform UI zones: keep captions out)")
    worst = min(order[r[0]] for r in res)
    print("RESULT:", ["FAIL", "WARN", "PASS"][worst])
    sys.exit(1 if worst == 0 else 0)


if __name__ == "__main__":
    main()
