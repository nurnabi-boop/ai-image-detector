#!/usr/bin/env python3
"""Pick the strongest frame of a video and turn it into a cover / thumbnail.

Usage:
  python3 thumbnail.py final.mp4 --title "I made $3,130 in a week" --out cover.jpg
  python3 thumbnail.py final.mp4 --at 4.2 --title "..." --size 1280x720 --accent "#E5141F"
  python3 thumbnail.py final.mp4 --candidates 6     # sheet of the 6 best frames to choose from

Scores frames for sharpness, exposure, colour and contrast (motion blur and dark
frames lose), then sets the title in heavy condensed caps with one accent word
(*star* it: "I made *$3,130* in a week"). Needs opencv-python, numpy, pillow.
"""
import argparse, re, subprocess
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def font(pattern, size):
    try:
        path = subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True, text=True).stdout.strip()
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def score_frames(path, step=0.25):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    out = []
    for f in range(0, n, max(1, int(fps * step))):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, im = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(im, (320, int(320 * im.shape[0] / im.shape[1]))), cv2.COLOR_BGR2GRAY)
        sharp = cv2.Laplacian(g, cv2.CV_64F).var()
        bright = g.mean() / 255
        sat = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1].mean() / 255
        s = np.log1p(sharp) * 1.0 + (1 - abs(bright - 0.5) * 2) * 2.0 + sat * 1.5 + g.std() / 64
        out.append((s, f / fps, im))
    cap.release()
    return sorted(out, key=lambda x: -x[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default="cover.jpg")
    ap.add_argument("--title", default="")
    ap.add_argument("--at", type=float, default=None)
    ap.add_argument("--size", default=None, help="WxH; default keeps the video's shape at 1080 wide")
    ap.add_argument("--accent", default="#E5141F")
    ap.add_argument("--candidates", type=int, default=0)
    a = ap.parse_args()

    frames = score_frames(a.video)
    if a.candidates:
        best, picked = [], []
        for s, t, im in frames:  # spread picks out in time
            if all(abs(t - p) > 1.0 for p in picked):
                picked.append(t); best.append((t, im))
            if len(best) >= a.candidates:
                break
        th = [Image.fromarray(cv2.cvtColor(cv2.resize(im, (270, int(270 * im.shape[0] / im.shape[1]))), cv2.COLOR_BGR2RGB)) for _, im in best]
        sheet = Image.new("RGB", (270 * len(th), th[0].height + 30), "white")
        d = ImageDraw.Draw(sheet)
        for i, (im, (t, _)) in enumerate(zip(th, best)):
            sheet.paste(im, (i * 270, 0)); d.text((i * 270 + 8, th[0].height + 8), f"{t:.2f}s", fill="black")
        sheet.save(a.out, quality=92); print("Wrote", a.out, "- pick one and pass --at"); return

    if a.at is not None:
        cap = cv2.VideoCapture(a.video); cap.set(cv2.CAP_PROP_POS_MSEC, a.at * 1000); _, im = cap.read(); t = a.at
    else:
        _, t, im = frames[0]
    img = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB))
    W, H = (int(v) for v in a.size.split("x")) if a.size else (1080, int(1080 * img.height / img.width))
    s = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * s + 0.5), int(img.height * s + 0.5)), Image.LANCZOS)
    img = img.crop(((img.width - W) // 2, (img.height - H) // 2, (img.width - W) // 2 + W, (img.height - H) // 2 + H))

    if a.title:
        # soft dark gradient under the text for legibility, no glow
        grad = Image.new("L", (1, 256)); grad.putdata([int(max(0, (i - 96)) * 0.9) for i in range(256)])
        shade = grad.resize((W, int(H * 0.55)))
        black = Image.new("RGB", (W, shade.height), (10, 10, 10))
        img.paste(black, (0, H - shade.height), shade)
        d = ImageDraw.Draw(img)
        words = a.title.upper().split()
        size = int(W * 0.13)
        f = font("Anton", size)
        lines, cur = [], []
        for w in words:  # wrap to 88% width
            test = " ".join(cur + [w]).replace("*", "")
            if cur and d.textlength(test, font=f) > W * 0.88:
                lines.append(cur); cur = [w]
            else:
                cur.append(w)
        lines.append(cur)
        y = H - int(H * 0.08) - len(lines) * int(size * 1.02)
        acc = tuple(int(a.accent.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        for ln in lines:
            x = int(W * 0.06)
            for w in ln:
                hero = w.startswith("*") and w.endswith("*") or w.startswith("*")
                txt = w.replace("*", "")
                d.text((x, y), txt, font=f, fill=acc if "*" in w else (255, 255, 255))
                x += int(d.textlength(txt + " ", font=f))
            y += int(size * 1.02)
    img.save(a.out, quality=94)
    print(f"Wrote {a.out} ({W}x{H}) from {t:.2f}s")


if __name__ == "__main__":
    main()
