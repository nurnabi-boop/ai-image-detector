#!/usr/bin/env python3
"""Listen to the final mix with Whisper and check every script line is still clear and in sync.

Usage: python3 listen.py final.mp4 --script script.txt [--shotlist work/plan/shotlist.json] [--model base]

For each script line it reports what Whisper heard, a word accuracy score, and (with a shot list)
how far the heard words drift from the planned card times. Lines under 85% accuracy usually mean
music or effects are masking the voice there: duck harder or move the effect.
Writes listen.json next to the video. Needs faster-whisper.
"""
import argparse, difflib, json, os, re, sys


def norm(w):
    return re.sub(r"[^a-z0-9$%]", "", w.lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--script", required=True)
    ap.add_argument("--shotlist")
    ap.add_argument("--model", default="base")
    a = ap.parse_args()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("pip install faster-whisper")
    m = WhisperModel(a.model, compute_type="int8")
    segs, _ = m.transcribe(a.video, word_timestamps=True, vad_filter=True)
    heard = [{"w": norm(w.word), "raw": w.word.strip(), "t": w.start} for s in segs for w in (s.words or []) if norm(w.word)]
    lines = [re.sub(r"^\[[\w-]+\]\s*", "", l.strip()) for l in open(a.script, encoding="utf-8") if l.strip()]
    toks, owner = [], []
    for i, l in enumerate(lines):
        for t in l.split():
            if norm(t):
                toks.append(norm(t)); owner.append(i)
    sm = difflib.SequenceMatcher(a=toks, b=[h["w"] for h in heard], autojunk=False)
    hit = {}
    for x, y, size in sm.get_matching_blocks():
        for k in range(size):
            hit[x + k] = y + k
    plan = json.load(open(a.shotlist)) if a.shotlist else None
    out, bad = [], 0
    for i, l in enumerate(lines):
        ids = [k for k, o in enumerate(owner) if o == i]
        got = [hit[k] for k in ids if k in hit]
        acc = len(got) / max(1, len(ids))
        heard_text = " ".join(heard[j]["raw"] for j in range(min(got), max(got) + 1)) if got else ""
        drift = None
        if plan and got:
            pl = next((r for r in plan["lines"] if r["line"] == i + 1), None)
            if pl and pl.get("start") not in ("", None):
                drift = round(heard[min(got)]["t"] - (pl["start"] + 0.06), 3)
        flag = acc < 0.85 or (drift is not None and abs(drift) > 0.12)
        bad += flag
        out.append({"line": i + 1, "text": l, "heard": heard_text, "accuracy": round(acc, 2), "drift_s": drift, "flag": flag})
        status = "FIX " if flag else "ok  "
        print(f"{status} {i + 1:>2} {acc * 100:5.0f}%  {'' if drift is None else f'drift {drift:+.2f}s'}  {l}")
    p = os.path.splitext(a.video)[0] + "_listen.json"
    json.dump({"overall": round(sm.ratio(), 3), "lines": out}, open(p, "w"), indent=1)
    print(f"\nOverall match {sm.ratio() * 100:.0f}%, {bad} line(s) to fix. Wrote {p}")


if __name__ == "__main__":
    main()
