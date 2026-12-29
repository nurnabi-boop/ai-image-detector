#!/usr/bin/env python3
"""Put stills of your edit next to the reference frames they copy, and measure the differences.

Usage:
  python3 compare.py ours.mp4 ref.mp4 --pairs 1.2:0.8,4.0:3.1 --out work/compare
  python3 compare.py ours.mp4 ref.mp4 --auto 6 --out work/compare        # busiest moments of each, paired in order
  python3 compare.py frames_dir/ ref.mp4 --pairs ... --out ...            # stills from render_motion.py --sheet

Writes compare.jpg (ours left, reference right, with the numbers under each pair) and compare.json.
Flags: brightness, contrast, saturation, palette distance, accent colour missing, text size and density,
and where the busy area sits in the frame. Fix every flag you agree with before the full render.
"""
import argparse, glob, json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw


def grab(src, t, w=640):
    if os.path.isdir(src):
        files = sorted(glob.glob(os.path.join(src, "*.png")) + glob.glob(os.path.join(src, "*.jpg")))
        if not files:
            sys.exit(f"No stills in {src}")
        def ftime(f):
            import re
            m = re.findall(r"[0-9]+(?:\.[0-9]+)?", os.path.basename(f))
            return float(m[-1]) if m else 0
        f = min(files, key=lambda f: abs(ftime(f) - t))
        im = Image.open(f).convert("RGB")
    else:
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-f", "image2pipe",
                            "-vcodec", "png", "-"], capture_output=True)
        if not r.stdout:
            sys.exit(f"Could not read a frame at {t}s from {src}")
        from io import BytesIO
        im = Image.open(BytesIO(r.stdout)).convert("RGB")
    return im.resize((w, int(w * im.height / im.width)))


def busiest(src, n):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-an", "-vf", "fps=6,scale=96:-2,format=gray", "-f", "rawvideo", "-"],
                       capture_output=True)
    w = 96
    data = np.frombuffer(r.stdout, np.uint8)
    h = len(data) // w
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-select_streams", "v:0", "-of", "csv=p=0", src],
                           capture_output=True, text=True).stdout.strip().split(",")
    fh = int(96 * int(probe[1]) / int(probe[0])) // 2 * 2
    frames = data[: (len(data) // (w * fh)) * w * fh].reshape(-1, fh, w).astype(np.float32)
    if len(frames) < 3:
        return [0.5]
    busy = []
    for i in range(1, len(frames)):
        edges = np.abs(np.diff(frames[i], axis=1)).mean() + np.abs(np.diff(frames[i], axis=0)).mean()
        busy.append(edges + np.abs(frames[i] - frames[i - 1]).mean() * 0.5)
    busy = np.array(busy)
    picks = []
    for i in np.argsort(busy)[::-1]:
        t = (i + 1) / 6
        if all(abs(t - p) > 1.0 for p in picks):
            picks.append(t)
        if len(picks) == n:
            break
    return sorted(picks)


def stats(im):
    x = np.asarray(im, np.float32) / 255
    g = x.mean(2)
    mx, mn = x.max(2), x.min(2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    px = (x.reshape(-1, 3) * 255)[::17]
    # simple palette: 5 clusters
    rng = np.random.default_rng(0)
    c = px[rng.choice(len(px), 5, replace=False)]
    for _ in range(10):
        lab = ((px[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        for k in range(5):
            if (lab == k).any():
                c[k] = px[lab == k].mean(0)
    share = np.bincount(lab, minlength=5) / len(px)
    pal = [c[k] for k in np.argsort(share)[::-1]]
    chroma = [p for p in pal if (p.max() - p.min()) > 60]
    edges = np.abs(np.diff(g, axis=1))
    strong = edges > 0.25
    rows = strong.mean(1)
    text_rows = rows > 0.04
    # height of the tallest run of text-like rows (approx. type size)
    run = best = 0
    for v in text_rows:
        run = run + 1 if v else 0
        best = max(best, run)
    h, w = g.shape
    ys, xs = np.nonzero(strong)
    centre = (float(xs.mean() / w), float(ys.mean() / h)) if len(xs) else (0.5, 0.5)
    return {"brightness": round(float(g.mean()), 3), "contrast": round(float(g.std()), 3), "saturation": round(float(sat.mean()), 3),
            "palette": ["#%02X%02X%02X" % tuple(int(v) for v in p) for p in pal],
            "accent": "#%02X%02X%02X" % tuple(int(v) for v in chroma[0]) if chroma else None,
            "detail": round(float(strong.mean()), 4), "type_px_share": round(best / h, 3), "busy_centre": [round(centre[0], 2), round(centre[1], 2)]}


def col_dist(a, b):
    if not a or not b:
        return None
    pa = np.array([int(a[i:i + 2], 16) for i in (1, 3, 5)], float)
    pb = np.array([int(b[i:i + 2], 16) for i in (1, 3, 5)], float)
    return float(np.linalg.norm(pa - pb))


def flags(o, r):
    f = []
    if abs(o["brightness"] - r["brightness"]) > 0.12:
        f.append(f"brightness {o['brightness']} vs {r['brightness']}")
    if abs(o["contrast"] - r["contrast"]) > 0.08:
        f.append(f"contrast {o['contrast']} vs {r['contrast']}")
    if abs(o["saturation"] - r["saturation"]) > 0.15:
        f.append(f"saturation {o['saturation']} vs {r['saturation']}")
    d = col_dist(o["accent"], r["accent"])
    if r["accent"] and not o["accent"]:
        f.append(f"reference accent {r['accent']} missing")
    elif d is not None and d > 90:
        f.append(f"accent {o['accent']} vs {r['accent']}")
    if r["type_px_share"] and abs(o["type_px_share"] - r["type_px_share"]) > 0.06:
        f.append(f"type size {o['type_px_share']} vs {r['type_px_share']} of frame height")
    if r["detail"] and (o["detail"] > r["detail"] * 1.8 or o["detail"] < r["detail"] * 0.45):
        f.append(f"busyness {o['detail']} vs {r['detail']}")
    if abs(o["busy_centre"][1] - r["busy_centre"][1]) > 0.2:
        f.append(f"focus height {o['busy_centre'][1]} vs {r['busy_centre'][1]}")
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ours")
    ap.add_argument("ref")
    ap.add_argument("--pairs", help="our_time:ref_time, comma separated")
    ap.add_argument("--auto", type=int, default=0, help="pair the N busiest moments of each")
    ap.add_argument("--out", default="work/compare")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.pairs:
        pairs = [tuple(float(v) for v in p.split(":")) for p in args.pairs.split(",") if p]
    else:
        n = args.auto or 6
        if os.path.isdir(args.ours):
            sys.exit("With a folder of stills, give --pairs.")
        a, b = busiest(args.ours, n), busiest(args.ref, n)
        pairs = list(zip(a, b))
    W = 640
    tiles, report = [], []
    for ot, rt in pairs:
        o, r = grab(args.ours, ot, W), grab(args.ref, rt, W)
        so, sr = stats(o), stats(r)
        fl = flags(so, sr)
        report.append({"ours_t": ot, "ref_t": rt, "ours": so, "ref": sr, "flags": fl})
        h = max(o.height, r.height)
        tile = Image.new("RGB", (W * 2 + 12, h + 70), (16, 16, 16))
        tile.paste(o, (0, 0)); tile.paste(r, (W + 12, 0))
        d = ImageDraw.Draw(tile)
        d.text((6, h + 6), f"ours {ot:.2f}s   b{so['brightness']} c{so['contrast']} s{so['saturation']} accent {so['accent']}", fill=(230, 230, 230))
        d.text((W + 18, h + 6), f"ref {rt:.2f}s   b{sr['brightness']} c{sr['contrast']} s{sr['saturation']} accent {sr['accent']}", fill=(230, 230, 230))
        d.text((6, h + 26), ("FIX: " + "; ".join(fl)) if fl else "matches within tolerance", fill=(255, 110, 110) if fl else (120, 220, 140))
        tiles.append(tile)
    sheet = Image.new("RGB", (W * 2 + 12, sum(t.height for t in tiles) + 8 * len(tiles)), (0, 0, 0))
    y = 0
    for t in tiles:
        sheet.paste(t, (0, y)); y += t.height + 8
    sheet.save(os.path.join(args.out, "compare.jpg"), quality=90)
    json.dump(report, open(os.path.join(args.out, "compare.json"), "w"), indent=1)
    bad = sum(1 for r in report if r["flags"])
    print(f"{len(report)} pairs, {bad} with differences. See {args.out}/compare.jpg")
    for r in report:
        if r["flags"]:
            print(f"  {r['ours_t']:.2f}s vs ref {r['ref_t']:.2f}s: " + "; ".join(r["flags"]))


if __name__ == "__main__":
    main()
