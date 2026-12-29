#!/usr/bin/env python3
"""Build the warm cinematic grade as a 33-point .cube LUT.

Usage: python3 make_lut.py --out grade.cube [--contrast 0.32] [--warmth 1.0] [--gamma 0.95]

Apply with ffmpeg: -vf "lut3d=grade.cube" (add :enable='between(t,a,b)' for live-action ranges only).
Neutral brights and pure graphic colours are protected, so white cards and brand colours stay exact.
"""
import argparse
import numpy as np


def rgb_to_hsv(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rm = m & (mx == r); gm = m & (mx == g) & ~rm; bm = m & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    h = h / 6
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return h, s, mx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="grade.cube")
    ap.add_argument("--size", type=int, default=33)
    ap.add_argument("--contrast", type=float, default=0.32, help="blend toward an S-curve, 0 to 1")
    ap.add_argument("--warmth", type=float, default=1.0, help="split-tone strength, 0 to 2")
    ap.add_argument("--gamma", type=float, default=0.95)
    a = ap.parse_args()

    n = a.size
    g = np.linspace(0, 1, n)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")  # .cube order: red changes fastest
    c = np.stack([r, gg, b], -1).reshape(-1, 3)
    orig = c.copy()

    smooth = c * c * (3 - 2 * c)
    c = c + a.contrast * (smooth - c)
    lum = (c @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    hi = np.clip((lum - 0.5) * 2, 0, 1)
    sh = np.clip((0.5 - lum) * 2, 0, 1)
    c = c + a.warmth * (hi * np.array([0.040, 0.014, -0.034]) + sh * np.array([-0.020, 0.008, 0.026]))
    c = np.clip(c, 0, 1)

    h, s, v = rgb_to_hsv(c)
    skin = np.exp(-((h - 0.07) / 0.05) ** 2)
    green = np.exp(-((h - 0.33) / 0.07) ** 2)
    factor = 1 + 0.16 * skin - 0.12 * green
    grey = c.mean(-1, keepdims=True)
    c = grey + (c - grey) * factor[:, None]
    c = np.clip(c, 0, 1) ** a.gamma

    _, s0, v0 = rgb_to_hsv(orig)
    protect = ((s0 < 0.06) & (v0 > 0.88)) | (s0 > 0.72)
    c[protect] = orig[protect]

    with open(a.out, "w") as fh:
        fh.write(f'TITLE "prostylelab warm grade"\nLUT_3D_SIZE {n}\n')
        for row in c:
            fh.write(f"{row[0]:.6f} {row[1]:.6f} {row[2]:.6f}\n")
    print(f"Wrote {a.out} ({n}^3 points)")


if __name__ == "__main__":
    main()
