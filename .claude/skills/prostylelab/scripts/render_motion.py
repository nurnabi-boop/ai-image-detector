#!/usr/bin/env python3
"""Film an HTML/CSS/JS motion design into a frame-perfect video.

Usage:
  python3 render_motion.py motion.html out.mp4 --size 1080x1920 --fps 30 --duration 8
  python3 render_motion.py motion.html still.png --at 2.4          # one frame, for storyboards
  python3 render_motion.py motion.html sheet.jpg --sheet 12        # contact sheet of 12 frames
  --audio music.wav  adds a soundtrack, --alpha writes a transparent .mov (ProRes 4444) for overlays

The page runs on a virtual clock: CSS animations, Web Animations, GSAP,
requestAnimationFrame, performance.now and Date all step exactly 1/fps per frame,
so the output never stutters or drops frames, however slow the machine.
The page can read window.PROSTYLELAB = {t, fps, duration, frame} and may define
window.prostylelabSeek(t) to draw itself at time t (canvas, three.js, etc.).
Set the length in the page with <meta name="prostylelab-duration" content="8"> or --duration.
Needs: pip install playwright && playwright install chromium
"""
import argparse, os, subprocess, sys

CLOCK = """
(() => {
  let now = 0; const cbs = new Map(); let id = 0;
  const realDate = Date;
  window.__prostylelabSet = (ms) => { now = ms; };
  performance.now = () => now;
  window.Date = class extends realDate {
    constructor(...a) { if (a.length) super(...a); else super(1767225600000 + now); }
    static now() { return 1767225600000 + now; }
  };
  window.requestAnimationFrame = (cb) => { id += 1; cbs.set(id, cb); return id; };
  window.cancelAnimationFrame = (i) => cbs.delete(i);
  window.__prostylelabTick = () => { const list = [...cbs.values()]; cbs.clear(); list.forEach(cb => cb(now)); };
})();
"""

SEEK = """
async (t) => {
  const ms = t * 1000;
  window.__prostylelabSet(ms);
  window.PROSTYLELAB = Object.assign(window.PROSTYLELAB || {}, {t});
  document.getAnimations().forEach(a => { a.pause(); a.currentTime = ms; });
  if (window.gsap && gsap.globalTimeline) { gsap.globalTimeline.pause(); gsap.globalTimeline.seek(t, false); }
  if (window.prostylelabSeek) await window.prostylelabSeek(t);
  window.__prostylelabTick(); window.__prostylelabTick();
  await document.fonts.ready;
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html"); ap.add_argument("out")
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--duration", type=float, default=None)
    ap.add_argument("--at", type=float, default=None, help="render a single frame at this time")
    ap.add_argument("--sheet", type=int, default=0, help="contact sheet with this many frames")
    ap.add_argument("--audio", default=None)
    ap.add_argument("--alpha", action="store_true", help="transparent background, ProRes 4444 .mov")
    ap.add_argument("--crf", type=int, default=16)
    a = ap.parse_args()
    W, H = (int(v) for v in a.size.lower().split("x"))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("pip install playwright && playwright install chromium")

    url = "file://" + os.path.abspath(a.html)
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=["--force-color-profile=srgb", "--disable-gpu-vsync"])
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        pg.add_init_script(CLOCK)
        pg.goto(url, wait_until="load")
        pg.evaluate("document.fonts.ready")
        dur = a.duration or pg.evaluate(
            "(() => { const m = document.querySelector('meta[name=prostylelab-duration]'); return m ? +m.content : 0 })()") or 6
        pg.evaluate(f"window.PROSTYLELAB = {{fps: {a.fps}, duration: {dur}}}")
        fmt = "png" if a.alpha or a.out.lower().endswith(".png") else "jpeg"
        shot = lambda: pg.screenshot(type=fmt, omit_background=a.alpha, **({"quality": 95} if fmt == "jpeg" else {}))

        if a.at is not None:
            pg.evaluate(SEEK, a.at)
            open(a.out, "wb").write(shot()); print("Wrote", a.out); return

        if a.sheet:
            import io
            from PIL import Image, ImageDraw
            n = a.sheet; cols = min(6, n); rows = (n + cols - 1) // cols
            tw = 300; th = int(tw * H / W)
            sheet = Image.new("RGB", (cols * tw, rows * (th + 24)), "white")
            for i in range(n):
                t = dur * (i + 0.5) / n
                pg.evaluate(SEEK, t)
                im = Image.open(io.BytesIO(shot())).convert("RGB").resize((tw, th))
                x, y = (i % cols) * tw, (i // cols) * (th + 24)
                sheet.paste(im, (x, y)); ImageDraw.Draw(sheet).text((x + 6, y + th + 5), f"{t:.2f}s", fill="black")
            sheet.save(a.out, quality=90); print("Wrote", a.out); return

        frames = int(round(dur * a.fps))
        if a.alpha:
            enc = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"]
            src = ["-f", "image2pipe", "-c:v", "png", "-r", str(a.fps), "-i", "-"]
        else:
            enc = ["-c:v", "libx264", "-crf", str(a.crf), "-preset", "slow", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart"]
            src = ["-f", "image2pipe", "-c:v", "mjpeg", "-r", str(a.fps), "-i", "-"]
        aud = (["-i", a.audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-shortest"]
               if a.audio else [])
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", *src, *aud, *enc, a.out], stdin=subprocess.PIPE)
        for f in range(frames):
            pg.evaluate(SEEK, f / a.fps)
            p.stdin.write(shot())
            if f % int(a.fps * 2) == 0:
                print(f"\rframe {f}/{frames}", end="", flush=True)
        p.stdin.close(); p.wait(); b.close()
        print(f"\rWrote {a.out}: {frames} frames, {dur}s at {a.fps} fps, {W}x{H}")


if __name__ == "__main__":
    main()
