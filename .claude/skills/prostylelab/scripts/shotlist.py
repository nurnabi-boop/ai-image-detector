#!/usr/bin/env python3
"""Turn a script and a voiceover into a timed shot list, line by line, landing on the words.

Usage:
  python3 shotlist.py script.txt --voice vo.wav --out work/plan [--refs refA,refB] [--max-words 4]
  python3 shotlist.py script.txt --words work/vo/words.json --out work/plan

script.txt: one spoken line per line. Optional beat tag at the start of a line:
  [hook] I made $3,000 editing with AI.
  [product] It's called ProStyleLab.
  [how] Drop in an edit you love.
  [result] ...   [next] ...   [cta] ...
Untagged lines get a beat from their position (hook, product, how, result, next, cta).

Writes into --out:
  shotlist.json / shotlist.csv  every line with start, end, hold, cards, accent word, beat, reference and sound slots
  cards.csv                     one row per text card (one idea, short stacked lines) with its exact in/out times
  shotlist.md                   a readable shot list to send the user before building
Checks every card is held long enough to read and flags lines the voice skipped or changed.
"""
import argparse, csv, difflib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BEATS = ["hook", "product", "how", "result", "next", "cta"]


def norm(w):
    return re.sub(r"[^a-z0-9$%]", "", w.lower().replace("’", "'"))


def load_words(args):
    if args.words:
        w = json.load(open(args.words))
        return w.get("words", w) if isinstance(w, dict) else w
    if not args.voice:
        sys.exit("Give --voice (audio file) or --words (words.json).")
    out = os.path.join(args.out, "vo")
    subprocess.run([sys.executable, os.path.join(HERE, "transcribe.py"), args.voice, "--out", out], check=True)
    w = json.load(open(os.path.join(out, "words.json")))
    return w.get("words", w) if isinstance(w, dict) else w


def parse_script(path):
    lines = []
    for raw in open(path, encoding="utf-8"):
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^\[(\w[\w-]*)\]\s*(.*)$", s)
        tag, text = (m.group(1).lower(), m.group(2)) if m else (None, s)
        lines.append({"tag": tag, "text": text})
    n = len(lines)
    for i, l in enumerate(lines):
        if not l["tag"]:
            l["tag"] = BEATS[min(len(BEATS) - 1, int(i / max(1, n) * len(BEATS)))] if i else "hook"
            if i == n - 1:
                l["tag"] = "cta"
    return lines


def align(lines, words):
    """Map each script token to a spoken word index with a sequence match."""
    sw = [norm(w["word"]) for w in words]
    st, owner = [], []
    for li, l in enumerate(lines):
        for tok in l["text"].split():
            t = norm(tok)
            if t:
                st.append(t); owner.append(li)
    sm = difflib.SequenceMatcher(a=st, b=sw, autojunk=False)
    tok2word = {}
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            tok2word[a + k] = b + k
    per_line = {}
    for ti, li in enumerate(owner):
        if ti in tok2word:
            per_line.setdefault(li, []).append(tok2word[ti])
    return per_line, sm.ratio()


def accent(text):
    toks = text.split()
    nums = [t for t in toks if re.search(r"\d|\$|%", t)]
    if nums:
        return nums[0].strip(",.!?")
    caps = [t for t in toks[1:] if t[:1].isupper()]
    if caps:
        return caps[0].strip(",.!?")
    stop = set("a an the and or but to of in on for with is it's its i you your my me we our this that it be are was so just".split())
    cand = [t.strip(",.!?") for t in toks if norm(t) not in stop]
    return max(cand, key=len) if cand else (toks[-1].strip(",.!?") if toks else "")


def cards_for(line_words, words, max_words):
    """Split a spoken line into cards of up to max_words, breaking at punctuation when possible."""
    cards, cur = [], []
    for wi in line_words:
        cur.append(wi)
        w = words[wi]["word"]
        if len(cur) >= max_words or re.search(r"[,.!?:;]$", w):
            cards.append(cur); cur = []
    if cur:
        cards.append(cur)
    return cards


def read_time(n_words):
    return 0.25 + n_words / 4.5  # seconds a viewer needs to read a short punchy card


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--voice")
    ap.add_argument("--words")
    ap.add_argument("--out", default="work/plan")
    ap.add_argument("--refs", default="", help="library reference ids to draw patterns and sounds from, in order of preference")
    ap.add_argument("--max-words", type=int, default=4)
    ap.add_argument("--lead", type=float, default=0.06, help="seconds a card lands before its first word")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    words = load_words(args)
    lines = parse_script(args.script)
    per_line, ratio = align(lines, words)

    # sound suggestions from library references
    sound_rule, ref_ids = {}, [r for r in args.refs.split(",") if r]
    if ref_ids:
        try:
            sys.path.insert(0, HERE)
            from library import load, root
            idx = load()
            for rid in ref_ids:
                r = next((x for x in idx["refs"] if x["id"] == rid), None)
                if r:
                    for mv, kind in r.get("summary", {}).get("sound_for_motion", {}).items():
                        sound_rule.setdefault(mv, f"{kind} (from {rid})")
        except Exception as e:
            print("library not available:", e, file=sys.stderr)

    rows, cards_rows, warnings = [], [], []
    for li, l in enumerate(lines):
        idxs = sorted(per_line.get(li, []))
        if not idxs:
            warnings.append(f"line {li + 1} not found in the voiceover: \"{l['text']}\"")
            rows.append({"line": li + 1, "beat": l["tag"], "text": l["text"], "start": "", "end": "", "hold": "",
                         "accent": accent(l["text"]), "cards": [], "reference": "", "move_in": "", "sound": "", "note": "not spoken"})
            continue
        start = max(0, words[idxs[0]]["start"] - args.lead)
        nxt = sorted(per_line.get(li + 1, []))
        end = words[nxt[0]]["start"] - args.lead if nxt else words[idxs[-1]]["end"] + 0.6
        cs = cards_for(idxs, words, args.max_words)
        line_cards = []
        for ci, c in enumerate(cs):
            cin = max(0, words[c[0]]["start"] - args.lead)
            cout = words[cs[ci + 1][0]]["start"] - args.lead if ci + 1 < len(cs) else end
            text = " ".join(words[k]["word"].strip() for k in c)
            need = read_time(len(c))
            ok = (cout - cin) >= need
            if not ok:
                warnings.append(f"line {li + 1} card \"{text}\" holds {cout - cin:.2f}s, needs {need:.2f}s: merge it or let it overlap the next word")
            line_cards.append({"text": text, "in": round(cin, 3), "out": round(cout, 3), "readable": ok,
                               "words": [{"w": words[k]["word"].strip(), "t": round(words[k]["start"], 3)} for k in c]})
            cards_rows.append({"line": li + 1, "card": ci + 1, "text": text, "in": round(cin, 3), "out": round(cout, 3),
                               "hold": round(cout - cin, 2), "readable": ok,
                               "word_times": " ".join(f"{words[k]['word'].strip()}@{words[k]['start']:.2f}" for k in c)})
        spoken = " ".join(words[k]["word"].strip() for k in idxs)
        diff = difflib.SequenceMatcher(a=[norm(t) for t in l["text"].split()], b=[norm(t) for t in spoken.split()]).ratio()
        if diff < 0.85:
            warnings.append(f"line {li + 1} was spoken differently: script \"{l['text']}\" / voice \"{spoken}\"")
        move = "cut" if li == 0 else ""
        rows.append({"line": li + 1, "beat": l["tag"], "text": l["text"], "start": round(start, 3), "end": round(end, 3),
                     "hold": round(end - start, 2), "accent": accent(l["text"]), "cards": line_cards,
                     "reference": ref_ids[0] if ref_ids else "", "move_in": move,
                     "sound": sound_rule.get("text-or-element", ""), "note": ""})

    # breaths: a short pause before key lines (hook result and cta)
    for r in rows:
        if r["beat"] in ("result", "cta") and r["start"] != "":
            r["note"] = (r["note"] + " short breath before this line").strip()

    logo_lines = [r["line"] for r in rows if r["beat"] == "cta"]
    plan = {"script": os.path.abspath(args.script), "match": round(ratio, 3), "lines": rows, "warnings": warnings,
            "logo_line": logo_lines[-1] if logo_lines else None,
            "sound_for_motion": sound_rule,
            "rules": ["every line lands on its first word", "one idea per card, short stacked lines",
                      "new word lights up in the accent colour then settles to white",
                      "logo appears once, on the final call to action", "no dips to black between scenes"]}
    json.dump(plan, open(os.path.join(args.out, "shotlist.json"), "w"), indent=1)

    with open(os.path.join(args.out, "shotlist.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["line", "beat", "start", "end", "hold", "text", "accent", "cards", "reference", "move_in", "sound", "note"])
        for r in rows:
            w.writerow([r["line"], r["beat"], r["start"], r["end"], r["hold"], r["text"], r["accent"], len(r["cards"]),
                        r["reference"], r["move_in"], r["sound"], r["note"]])
    with open(os.path.join(args.out, "cards.csv"), "w", newline="") as f:
        if cards_rows:
            w = csv.DictWriter(f, fieldnames=list(cards_rows[0].keys())); w.writeheader(); w.writerows(cards_rows)

    with open(os.path.join(args.out, "shotlist.md"), "w") as f:
        f.write(f"# Shot list\n\nScript matched to the voiceover: {ratio * 100:.0f}%\n\n")
        f.write("| # | beat | time | line | accent | cards | copies | move in | sound |\n|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            t = f"{r['start']:.2f}-{r['end']:.2f}" if r["start"] != "" else "not spoken"
            f.write(f"| {r['line']} | {r['beat']} | {t} | {r['text']} | {r['accent']} | {len(r['cards'])} | {r['reference']} | {r['move_in']} | {r['sound']} |\n")
        if warnings:
            f.write("\n## Check\n" + "\n".join(f"- {x}" for x in warnings) + "\n")
    print(open(os.path.join(args.out, "shotlist.md")).read())


if __name__ == "__main__":
    main()
