#!/usr/bin/env python3
"""Word-level transcript for caption timing.

Usage: python3 transcribe.py video.mp4 --out work [--model base] [--lang en]

Writes words.json (every word with start/end), transcript.txt, and captions.srt
(short phrases, ready to burn in or restyle). Needs faster-whisper
(pip install faster-whisper). If its model download is blocked, download a
model folder elsewhere and pass it with --model /path/to/model.
"""
import argparse, json, os, sys


def ts(t):
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default="work")
    ap.add_argument("--model", default="base")
    ap.add_argument("--lang", default=None)
    ap.add_argument("--max-words", type=int, default=4, help="words per caption phrase in the SRT")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("Install faster-whisper first: pip install faster-whisper")

    try:
        model = WhisperModel(args.model, device="cpu", compute_type="int8")
    except Exception as e:
        sys.exit(f"Could not load the '{args.model}' model ({e}). If downloads are blocked, "
                 "pass a local model folder with --model /path/to/model.")

    segs, info = model.transcribe(args.video, word_timestamps=True, vad_filter=True, language=args.lang)
    words = []
    for s in segs:
        for w in s.words or []:
            words.append({"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3),
                          "p": round(w.probability, 2)})

    with open(os.path.join(args.out, "words.json"), "w") as fh:
        json.dump({"language": info.language, "words": words}, fh, indent=1)
    with open(os.path.join(args.out, "transcript.txt"), "w") as fh:
        fh.write(" ".join(w["word"] for w in words))

    lines, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= args.max_words or w["word"].endswith((".", "?", "!", ",")):
            lines.append(cur); cur = []
    if cur:
        lines.append(cur)
    with open(os.path.join(args.out, "captions.srt"), "w") as fh:
        for i, ln in enumerate(lines, 1):
            fh.write(f"{i}\n{ts(ln[0]['start'])} --> {ts(ln[-1]['end'])}\n{' '.join(w['word'] for w in ln)}\n\n")

    if words:
        span = words[-1]["end"] - words[0]["start"]
        print(f"{len(words)} words, {len(words) / max(span, 1e-6) * 60:.0f} words per minute, language {info.language}")
    else:
        print("No speech found.")
    print(f"Wrote {args.out}/words.json, transcript.txt, captions.srt")


if __name__ == "__main__":
    main()
