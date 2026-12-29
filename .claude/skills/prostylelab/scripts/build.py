#!/usr/bin/env python3
"""Assemble a finished edit from one plan file: clips, transitions, overlays, grade,
captions, music, sound effects and master, in one command.

Usage:
  python3 build.py edit.json            # full render
  python3 build.py edit.json --preview  # fast 540p draft to check timing
  python3 build.py edit.json --stills 6 # key frames only, for approval

Every note from the user becomes a change to edit.json and a re-run, never a redo.
See examples/edit.json for every option. Needs ffmpeg; captions/sfx/master use the
sibling scripts.

edit.json
{
  "size": "1080x1920", "fps": 30, "out": "final.mp4",
  "clips": [
    {"src": "a.mp4", "in": 1.2, "out": 4.0,          // seconds in the source
     "speed": 1.0,                                    // 0.5 slow-mo ... 2.0 fast
     "fit": "cover",                                  // cover | blur | contain
     "x": 0.5,                                        // crop centre for cover, 0-1
     "move": "push",                                  // none | push | pull | drift
     "transition": "cut", "tdur": 0.25,               // into the NEXT clip
     "mute": false, "gain_db": 0}
  ],
  "overlays": [{"src": "title.mov", "start": 0.0}],   // render_motion.py --alpha output
  "lut": "grade.cube", "lut_mix": 0.8,
  "captions": {"words": "words.json", "style": "premium", "accent": "#E5141F"},
  "music": {"src": "song.mp3", "start": 0, "gain_db": -16, "duck": true, "fade_out": 1.5},
  "sfx": "cues.csv",
  "master": true
}
Transitions: cut, fade, dip (through black), flash (through white), whip, slide,
zoom, wipe, circle, blur (smooth dissolve).
"""
import argparse, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
XF = {"fade": "fade", "dip": "fadeblack", "flash": "fadewhite", "whip": "smoothleft",
      "slide": "slideup", "zoom": "zoomin", "wipe": "wiperight", "circle": "circleopen",
      "blur": "hblur"}


def run(cmd, quiet=True):
    if not quiet:
        print(" ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + r.stderr[-2500:])
    return r


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                          "-of", "json", path], capture_output=True, text=True).stdout
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    a = any(s["codec_type"] == "audio" for s in j["streams"])
    return (v["width"], v["height"]) if v else (0, 0), a, float(j["format"].get("duration", 0))


def atempo(speed):
    parts, s = [], speed
    while s > 2.0:
        parts.append("atempo=2.0"); s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5"); s /= 0.5
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def render_clip(c, i, W, H, fps, tmp, scale):
    src = c["src"]
    (sw, sh), has_a, dur = probe(src)
    t0, t1 = float(c.get("in", 0)), float(c.get("out", dur))
    speed = float(c.get("speed", 1.0))
    length = (t1 - t0) / speed
    w, h = int(W * scale) // 2 * 2, int(H * scale) // 2 * 2
    fit, move = c.get("fit", "cover"), c.get("move", "none")
    x = float(c.get("x", 0.5))
    m = {"push": (1.0, 1.08), "pull": (1.08, 1.0), "drift": (1.06, 1.06)}.get(move, (1.0, 1.0))
    z = f"({m[0]}+({m[1]}-{m[0]})*t/{length:.3f})"
    if fit == "contain":
        base = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"
    elif fit == "blur":
        base = (f"split[f][b];[b]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},gblur=sigma=30,"
                f"eq=brightness=-0.08[bg];[f]scale={w}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
    else:
        base = (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
                f"crop={w}:{h}:(iw-{w})*{x}:(ih-{h})/2")
    if move != "none":
        dx = "0.5" if move != "drift" else f"(0.35+0.3*t/{length:.3f})"
        base += (f",scale=w='ceil({w}*{z}/2)*2':h=-2:eval=frame,"
                 f"crop={w}:{h}:x='(iw-ow)*{dx}':y='(ih-oh)/2'")
    vf = f"trim={t0}:{t1},setpts=(PTS-STARTPTS)/{speed},{base},fps={fps},setsar=1,format=yuv420p"
    gain = float(c.get("gain_db", 0))
    if has_a and not c.get("mute"):
        af = f"atrim={t0}:{t1},asetpts=PTS-STARTPTS,{atempo(speed)},volume={gain}dB,aresample=48000,aformat=channel_layouts=stereo"
        ain = ["-filter_complex", f"[0:v]{vf}[v];[0:a]{af}[a]", "-map", "[v]", "-map", "[a]"]
    else:
        ain = ["-f", "lavfi", "-t", f"{length:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
               "-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "1:a"]
    out = os.path.join(tmp, f"clip{i:03d}.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", src, *ain, "-t", f"{length:.3f}", "-c:v", "libx264",
         "-crf", "16", "-preset", "veryfast", "-c:a", "aac", "-b:a", "256k", out])
    return out, probe(out)[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--preview", action="store_true", help="half-size fast draft")
    ap.add_argument("--stills", type=int, default=0, help="only export this many key frames")
    ap.add_argument("--keep", action="store_true", help="keep the working folder")
    a = ap.parse_args()

    p = json.load(open(a.plan))
    os.chdir(os.path.dirname(os.path.abspath(a.plan)))
    W, H = (int(v) for v in p.get("size", "1080x1920").split("x"))
    fps = p.get("fps", 30)
    scale = 0.5 if a.preview else 1.0
    out = p.get("out", "final.mp4")
    if a.preview:
        out = out.rsplit(".", 1)[0] + "_preview.mp4"
    tmp = tempfile.mkdtemp(prefix="prostylelab_")
    clips = p["clips"]
    if not clips:
        sys.exit("edit.json has no clips")

    print(f"Rendering {len(clips)} clips at {int(W * scale)}x{int(H * scale)}...")
    parts = [render_clip(c, i, W, H, fps, tmp, scale) for i, c in enumerate(clips)]

    # join with transitions
    ins, fc = [], []
    for f, _ in parts:
        ins += ["-i", f]
    cur_v, cur_a, cur_len = "0:v", "0:a", parts[0][1]
    for i in range(1, len(parts)):
        t = clips[i - 1].get("transition", "cut")
        d = min(float(clips[i - 1].get("tdur", 0.25)), parts[i][1] / 2, cur_len / 2)
        nv, na = f"v{i}", f"a{i}"
        if t == "cut" or t not in XF:
            fc.append(f"[{cur_v}][{cur_a}][{i}:v][{i}:a]concat=n=2:v=1:a=1[{nv}][{na}]")
            cur_len += parts[i][1]
        else:
            off = cur_len - d
            fc.append(f"[{cur_v}][{i}:v]xfade=transition={XF[t]}:duration={d:.3f}:offset={off:.3f}[{nv}]")
            fc.append(f"[{cur_a}][{i}:a]acrossfade=d={d:.3f}:c1=tri:c2=tri[{na}]")
            cur_len += parts[i][1] - d
        cur_v, cur_a = nv, na
    total = cur_len

    # overlays (transparent motion graphics)
    k = len(parts)
    for j, ov in enumerate(p.get("overlays", [])):
        ins += ["-i", ov["src"]]
        st = float(ov.get("start", 0))
        fc.append(f"[{k}:v]scale={int(W * scale)}:{int(H * scale)},setpts=PTS-STARTPTS+{st}/TB[o{j}]")
        fc.append(f"[{cur_v}][o{j}]overlay=eof_action=pass:format=auto[ov{j}]")
        cur_v = f"ov{j}"; k += 1

    # grade
    if p.get("lut"):
        mix = float(p.get("lut_mix", 1.0))
        fc.append(f"[{cur_v}]split[g0][g1];[g1]lut3d='{os.path.abspath(p['lut'])}'[g2];"
                  f"[g0][g2]blend=all_expr='A*(1-{mix})+B*{mix}'[gr]")
        cur_v = "gr"

    # captions
    cap = p.get("captions")
    if cap:
        ass = os.path.join(tmp, "captions.ass")
        cmd = [sys.executable, os.path.join(HERE, "captions.py"), cap["words"], "--style", cap.get("style", "premium"),
               "--size", f"{int(W * scale)}x{int(H * scale)}", "--out", ass]
        for key in ("accent", "hero", "y", "offset"):
            if key in cap:
                cmd += [f"--{key}", str(cap[key])]
        subprocess.run(cmd, check=True, capture_output=True)
        fc.append(f"[{cur_v}]ass='{ass}'[cap]")
        cur_v = "cap"

    # music with ducking
    mus = p.get("music")
    if mus:
        ins += ["-i", mus["src"]]
        g, fo = float(mus.get("gain_db", -16)), float(mus.get("fade_out", 1.5))
        fc.append(f"[{k}:a]atrim=start={float(mus.get('start', 0))},asetpts=PTS-STARTPTS,"
                  f"aresample=48000,aformat=channel_layouts=stereo,volume={g}dB,"
                  f"afade=t=in:d=0.3,afade=t=out:st={max(0, total - fo):.3f}:d={fo}[m]")
        if mus.get("duck", True):
            fc.append(f"[{cur_a}]asplit[vo][key];[m][key]sidechaincompress=threshold=0.04:ratio=8:attack=20:release=350[md];"
                      f"[vo][md]amix=inputs=2:normalize=0:duration=first[mix]")
        else:
            fc.append(f"[{cur_a}][m]amix=inputs=2:normalize=0:duration=first[mix]")
        cur_a = "mix"; k += 1

    stage = os.path.join(tmp, "assembled.mp4")
    if a.stills:
        fc.append(f"[{cur_v}]null[vout]")
        fc.append(f"[{cur_a}]anullsink")
        run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[vout]",
             "-an", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", stage])
        base = out.rsplit(".", 1)[0]
        for n in range(a.stills):
            t = total * (n + 0.5) / a.stills
            run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", stage, "-frames:v", "1",
                 f"{base}_still{n + 1:02d}.jpg"])
        print(f"Wrote {a.stills} stills: {base}_still01.jpg ...")
        shutil.rmtree(tmp, ignore_errors=True); return

    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", f"[{cur_v}]",
         "-map", f"[{cur_a}]" if not cur_a[0].isdigit() else cur_a, "-c:v", "libx264", "-crf",
         "23" if a.preview else "16", "-preset", "veryfast" if a.preview else "slow", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", stage])

    if p.get("sfx"):
        nxt = os.path.join(tmp, "sfx.mp4")
        subprocess.run([sys.executable, os.path.join(HERE, "sfx.py"), stage, p["sfx"], nxt], check=True)
        stage = nxt
    if p.get("master", True) and not a.preview:
        subprocess.run(["bash", os.path.join(HERE, "master.sh"), stage, out], check=True, capture_output=True)
    else:
        shutil.copy(stage, out)
    if a.keep:
        print("Working files:", tmp)
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"Wrote {out}: {total:.2f}s, {len(clips)} clips, {int(W * scale)}x{int(H * scale)} at {fps} fps")
    print("Next: python3 scripts/qa.py", out)


if __name__ == "__main__":
    main()
