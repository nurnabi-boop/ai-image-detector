#!/usr/bin/env python3
"""Turn landscape footage into vertical (or any ratio) without losing the subject.

Usage:
  python3 reframe.py wide.mp4 vertical.mp4                 # smart: follows the subject, holds steady
  python3 reframe.py wide.mp4 vertical.mp4 --mode blur     # whole frame, blurred fill behind
  python3 reframe.py wide.mp4 vertical.mp4 --mode center
  python3 reframe.py wide.mp4 vertical.mp4 --x 0.35        # fixed crop centre, 0-1 of width
  --size 1080x1920 (default), 1080x1350, 1080x1080 ...

Smart mode reads motion and detail across the frame, then moves a virtual camera
only when the subject drifts out of the middle, with eased, slow pans: it
reads as an operator, not a robot. Needs opencv-python and numpy.
"""
import argparse, subprocess, sys
import numpy as np


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip().split(",")
    n, d = out[2].split("/")
    return int(out[0]), int(out[1]), float(n) / float(d)


def has_audio(path):
    return bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
                                "stream=index", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip())


def track_centres(path, W, H, cw):
    import cv2
    cap = cv2.VideoCapture(path)
    small_w = 192
    sh = int(H * small_w / W)
    prev, raw = None, []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(f, (small_w, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        g = cv2.GaussianBlur(g, (5, 5), 0)
        edges = np.abs(cv2.Laplacian(g, cv2.CV_32F))
        motion = np.abs(g.astype(np.float32) - prev) if prev is not None else np.zeros_like(edges)
        prev = g.astype(np.float32)
        energy = edges * 0.4 + motion * 2.0
        energy *= np.exp(-((np.arange(sh)[:, None] / sh - 0.4) ** 2) / 0.18)  # faces sit high
        col = energy.sum(axis=0)
        col = np.convolve(col, np.ones(9) / 9, mode="same")
        raw.append(float(np.argmax(col) * 0.5 + (col * np.arange(small_w)).sum() / (col.sum() + 1e-6) * 0.5)
                   / small_w * W)
    cap.release()
    if not raw:
        sys.exit("Could not read video frames")
    # median filter, then a dead-zone camera with eased moves
    r = np.array(raw)
    k = 15
    med = np.array([np.median(r[max(0, i - k):i + k + 1]) for i in range(len(r))])
    half, dead = cw / 2, cw * 0.18
    cam, vel, out = med[0], 0.0, []
    for target in med:
        if abs(target - cam) > dead:
            goal = target - np.sign(target - cam) * dead * 0.5
            vel = vel * 0.9 + (goal - cam) * 0.012
        else:
            vel *= 0.8
        cam += vel
        cam = min(max(cam, half), W - half)
        out.append(cam)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--mode", choices=["smart", "blur", "center"], default="smart")
    ap.add_argument("--x", type=float, default=None, help="fixed crop centre, 0-1 of width")
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--crf", type=int, default=17)
    a = ap.parse_args()
    OW, OH = (int(v) for v in a.size.lower().split("x"))
    W, H, fps = probe(a.src)
    cw = min(W, int(round(H * OW / OH / 2) * 2))
    enc = ["-c:v", "libx264", "-crf", str(a.crf), "-preset", "medium", "-pix_fmt", "yuv420p"]
    aud = ["-map", "1:a?", "-c:a", "aac", "-b:a", "192k"] if has_audio(a.src) else []

    if a.mode == "blur":
        vf = (f"[0:v]split[a][b];[a]scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},"
              f"gblur=sigma=40,eq=brightness=-0.08[bg];[b]scale={OW}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-filter_complex", vf, "-map", "[v]",
                        "-map", "0:a?", *enc, "-c:a", "aac", a.dst], check=True)
    elif a.mode == "center" or a.x is not None:
        cx = (a.x if a.x is not None else 0.5) * W
        x0 = int(min(max(cx - cw / 2, 0), W - cw))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.src, "-vf",
                        f"crop={cw}:{H}:{x0}:0,scale={OW}:{OH}:flags=lanczos", "-map", "0:v", "-map", "0:a?",
                        *enc, "-c:a", "aac", a.dst], check=True)
    else:
        import cv2
        centres = track_centres(a.src, W, H, cw)
        cap = cv2.VideoCapture(a.src)
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s",
                              f"{OW}x{OH}", "-r", f"{fps}", "-i", "-", "-i", a.src, "-map", "0:v", *aud,
                              *enc, "-shortest", a.dst], stdin=subprocess.PIPE)
        for c in centres:
            ok, f = cap.read()
            if not ok:
                break
            x0 = int(round(min(max(c - cw / 2, 0), W - cw)))
            p.stdin.write(cv2.resize(f[:, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_LANCZOS4).tobytes())
        p.stdin.close(); p.wait()
        moves = np.abs(np.diff(centres)).sum() / W
        print(f"Smart crop: camera travelled {moves:.2f} frame widths over {len(centres) / fps:.1f}s")
    print("Wrote", a.dst)


if __name__ == "__main__":
    main()
