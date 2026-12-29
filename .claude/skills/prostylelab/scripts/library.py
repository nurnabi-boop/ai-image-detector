#!/usr/bin/env python3
"""ProStyleLab's memory: a library of references, breakdowns, style cards and sounds that persists between jobs.

Where it lives: $PROSTYLELAB_LIBRARY, else ./prostylelab-library if it exists, else ~/.prostylelab/library.
Keep it inside the user's project folder (or a connected folder) so it survives the session.

Commands:
  library.py add work/refA --name "fomo launch" --role motion,logo-ending --tags launch,dark,kinetic [--notes "..."]
        store a breakdown made by breakdown.py (and analyze.py output if it is in the same folder)
  library.py sounds REF_ID --video ref.mp4 --licence own|licensed|reference-only [--types whoosh,hit] [--min-db -40]
        cut every sound event of a stored reference into its own clip, tagged by type and by the move it lands on
  library.py pack ~/sounds --licence licensed [--name "my pack"]
        import a folder of sound files, measuring and tagging each one
  library.py style card.md --name clean-kinetic [--from REF_ID,REF_ID]
        save a confirmed style card
  library.py list [refs|sounds|styles]
  library.py find "launch dark"           search names, roles, tags, notes, sound types and moves
  library.py show REF_ID                  summary, sound-for-motion map, files
  library.py kit --for cut,zoom-or-scale --types whoosh,hit --out work/kit [--include-reference-only]
        copy usable sounds that match moves or types into a folder for sfx.py --kit
  library.py forget REF_ID                remove a reference and the sounds cut from it

Sounds marked reference-only are kept for study and timing, never for a render, unless the user
confirms they own or licensed that reference.
"""
import argparse, datetime, glob, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def root():
    env = os.environ.get("PROSTYLELAB_LIBRARY")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    if os.path.isdir("prostylelab-library"):
        return os.path.abspath("prostylelab-library")
    return os.path.expanduser("~/.prostylelab/library")


def load():
    r = root()
    os.makedirs(r, exist_ok=True)
    p = os.path.join(r, "index.json")
    if os.path.exists(p):
        return json.load(open(p))
    return {"version": 1, "refs": [], "sounds": [], "styles": []}


def save(idx):
    p = os.path.join(root(), "index.json")
    tmp = p + ".tmp"
    json.dump(idx, open(tmp, "w"), indent=1)
    os.replace(tmp, p)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "item"


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def get_ref(idx, rid):
    r = next((x for x in idx["refs"] if x["id"] == rid or x["name"] == rid), None)
    if not r:
        sys.exit(f"No reference '{rid}'. Try: library.py list refs")
    return r


def cmd_add(a):
    idx = load()
    bj = os.path.join(a.folder, "breakdown.json")
    if not os.path.exists(bj):
        sys.exit(f"{bj} not found. Run breakdown.py first.")
    data = json.load(open(bj))
    rid = slug(a.name)
    base = rid; n = 2
    while any(x["id"] == rid for x in idx["refs"]):
        rid = f"{base}-{n}"; n += 1
    dest = os.path.join(root(), "refs", rid)
    os.makedirs(dest, exist_ok=True)
    for name in ("breakdown.json", "breakdown.md", "events.csv", "sounds.csv", "motion.csv", "timeline.png",
                 "spectrogram.png", "words.json", "style.json", "sheet.jpg", "style_card_draft.md", "style_card.md"):
        p = os.path.join(a.folder, name)
        if os.path.exists(p):
            shutil.copy2(p, dest)
    if os.path.isdir(os.path.join(a.folder, "sheets")):
        shutil.copytree(os.path.join(a.folder, "sheets"), os.path.join(dest, "sheets"), dirs_exist_ok=True)
    role = [r.strip() for r in (a.role or ",".join(data.get("role", []))).split(",") if r.strip()]
    entry = {"id": rid, "name": a.name, "source": data.get("source"), "role": role,
             "tags": [t.strip() for t in (a.tags or "").split(",") if t.strip()], "notes": a.notes or "",
             "added": now(), "size": data.get("size"), "summary": data.get("summary", {}), "path": os.path.relpath(dest, root())}
    idx["refs"].append(entry)
    save(idx)
    print(f"Stored reference '{rid}' in {dest}")


def ffcut(src, start, end, out, pre=0.03, post=0.08):
    s = max(0, start - pre)
    d = max(0.05, end - s + post)
    fade = min(0.02, d / 4)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s:.3f}", "-t", f"{d:.3f}", "-i", src, "-vn", "-ac", "2", "-ar", "48000",
                    "-af", f"afade=t=in:d={fade:.3f},afade=t=out:st={max(0, d - fade * 2):.3f}:d={fade * 2:.3f}", out], check=True)


def cmd_sounds(a):
    idx = load()
    ref = get_ref(idx, a.ref)
    bd = json.load(open(os.path.join(root(), ref["path"], "breakdown.json")))
    src = a.video or bd.get("source")
    if not src or not os.path.exists(src):
        sys.exit("Give --video with the reference file.")
    types = {t.strip() for t in (a.types or "").split(",") if t.strip()}
    added = 0
    for k, e in enumerate(bd.get("events", [])):
        if e["type"] == "speech" or (types and e["type"] not in types) or e["level_db"] < a.min_db:
            continue
        d = os.path.join(root(), "sounds", e["type"])
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, f"{ref['id']}_{k:03d}.wav")
        ffcut(src, e["start"], e["end"], f)
        idx["sounds"] = [s for s in idx["sounds"] if s["file"] != os.path.relpath(f, root())]
        idx["sounds"].append({"file": os.path.relpath(f, root()), "type": e["type"], "lands_on": e.get("lands_on", "none"),
                              "dur": e["dur"], "level_db": e["level_db"], "centroid_hz": e["centroid_hz"],
                              "from": ref["id"], "at": e["start"], "licence": a.licence, "added": now()})
        added += 1
    save(idx)
    note = "" if a.licence != "reference-only" else " (reference-only: for study and timing, not for renders)"
    print(f"Cut {added} sounds from '{ref['id']}' into {os.path.join(root(), 'sounds')}{note}")


def cmd_pack(a):
    from breakdown import read_audio, sound_events, guess_kind, SR
    import numpy as np
    idx = load()
    files = [f for f in glob.glob(os.path.join(os.path.expanduser(a.folder), "**", "*"), recursive=True)
             if f.lower().endswith((".wav", ".mp3", ".aif", ".aiff", ".flac", ".ogg", ".m4a"))]
    pack = slug(a.name or os.path.basename(os.path.normpath(a.folder)))
    for f in files:
        x = read_audio(f)
        if len(x) < 200:
            continue
        ev, _, _ = sound_events(np.concatenate([np.zeros(SR // 10, np.float32), x]))
        main = max(ev, key=lambda e: e["level_db"]) if ev else None
        kind = main["type"] if main else "texture"
        name_hint = os.path.basename(f).lower()
        for word, t in (("whoosh", "whoosh"), ("swoosh", "whoosh"), ("swish", "whoosh"), ("riser", "riser"), ("rise", "riser"),
                        ("sub", "sub"), ("boom", "sub"), ("impact", "hit"), ("hit", "hit"), ("click", "click"), ("tap", "click"),
                        ("tick", "tick"), ("pop", "click"), ("type", "tick"), ("key", "tick")):
            if word in name_hint:
                kind = t; break
        d = os.path.join(root(), "sounds", kind)
        os.makedirs(d, exist_ok=True)
        dest = os.path.join(d, f"{pack}_{slug(os.path.splitext(os.path.basename(f))[0])}{os.path.splitext(f)[1].lower()}")
        shutil.copy2(f, dest)
        idx["sounds"].append({"file": os.path.relpath(dest, root()), "type": kind, "lands_on": "",
                              "dur": round(len(x) / SR, 3), "level_db": main["level_db"] if main else None,
                              "centroid_hz": main["centroid_hz"] if main else None, "from": pack,
                              "at": 0, "licence": a.licence, "added": now()})
    save(idx)
    print(f"Imported {len(files)} sounds from {a.folder} as '{pack}'")


def cmd_style(a):
    idx = load()
    sid = slug(a.name)
    d = os.path.join(root(), "styles")
    os.makedirs(d, exist_ok=True)
    shutil.copy2(a.card, os.path.join(d, sid + ".md"))
    idx["styles"] = [s for s in idx["styles"] if s["id"] != sid]
    idx["styles"].append({"id": sid, "name": a.name, "from": [x for x in (a.from_refs or "").split(",") if x],
                          "file": f"styles/{sid}.md", "added": now()})
    save(idx)
    print(f"Saved style '{sid}'")


def cmd_list(a):
    idx = load()
    what = a.what or "all"
    print(f"Library: {root()}")
    if what in ("all", "refs"):
        print(f"\nReferences ({len(idx['refs'])})")
        for r in idx["refs"]:
            s = r.get("summary", {})
            print(f"  {r['id']:<28} role={','.join(r['role']) or '-':<22} cuts/10s={s.get('cuts_per_10s', '-')} sounds/10s={s.get('sounds_per_10s', '-')}  tags={','.join(r['tags'])}")
    if what in ("all", "sounds"):
        from collections import Counter
        c = Counter((s["type"], s["licence"]) for s in idx["sounds"])
        print(f"\nSounds ({len(idx['sounds'])})")
        for (t, l), n in sorted(c.items()):
            print(f"  {t:<10} {l:<15} {n}")
    if what in ("all", "styles"):
        print(f"\nStyles ({len(idx['styles'])})")
        for s in idx["styles"]:
            print(f"  {s['id']:<28} from {','.join(s['from']) or '-'}")


def cmd_find(a):
    idx = load()
    q = [w for w in a.query.lower().split() if w]
    def score(text):
        return sum(text.count(w) for w in q)
    hits = []
    for r in idx["refs"]:
        t = " ".join([r["name"], " ".join(r["role"]), " ".join(r["tags"]), r["notes"], json.dumps(r.get("summary", {}))]).lower()
        if score(t):
            hits.append((score(t), "ref", r["id"]))
    for s in idx["styles"]:
        t = (s["name"] + " " + open(os.path.join(root(), s["file"])).read()).lower()
        if score(t):
            hits.append((score(t), "style", s["id"]))
    for s in idx["sounds"]:
        t = f"{s['type']} {s['lands_on']} {s['from']} {s['file']}".lower()
        if score(t):
            hits.append((score(t), "sound", s["file"]))
    for sc, kind, name in sorted(hits, reverse=True)[:40]:
        print(f"{kind:<6} {name}")
    if not hits:
        print("Nothing matched.")


def cmd_show(a):
    idx = load()
    r = get_ref(idx, a.ref)
    print(json.dumps({k: r[k] for k in ("id", "name", "role", "tags", "notes", "source", "added")}, indent=1))
    print("\nSummary:", json.dumps(r.get("summary", {}), indent=1))
    p = os.path.join(root(), r["path"])
    print("\nFiles:", ", ".join(sorted(os.listdir(p))))
    print(f"Read: {os.path.join(p, 'breakdown.md')}")


def cmd_kit(a):
    idx = load()
    moves = {x for x in (a.moves or "").split(",") if x}
    types = {x for x in (a.types or "").split(",") if x}
    os.makedirs(a.out, exist_ok=True)
    n = 0
    for s in idx["sounds"]:
        if s["licence"] == "reference-only" and not a.include_reference_only:
            continue
        if moves and s["lands_on"] not in moves and not (types and s["type"] in types):
            continue
        if types and s["type"] not in types and not (moves and s["lands_on"] in moves):
            continue
        src = os.path.join(root(), s["file"])
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(a.out, f"{s['type']}__{os.path.basename(src)}"))
            n += 1
    print(f"Copied {n} sounds into {a.out}" + ("" if n else " (none matched; import a pack with `library.py pack`)"))


def cmd_forget(a):
    idx = load()
    r = get_ref(idx, a.ref)
    shutil.rmtree(os.path.join(root(), r["path"]), ignore_errors=True)
    for s in [s for s in idx["sounds"] if s["from"] == r["id"]]:
        try:
            os.remove(os.path.join(root(), s["file"]))
        except FileNotFoundError:
            pass
    idx["sounds"] = [s for s in idx["sounds"] if s["from"] != r["id"]]
    idx["refs"] = [x for x in idx["refs"] if x["id"] != r["id"]]
    save(idx)
    print(f"Removed '{r['id']}'")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("add"); p.add_argument("folder"); p.add_argument("--name", required=True); p.add_argument("--role"); p.add_argument("--tags"); p.add_argument("--notes"); p.set_defaults(f=cmd_add)
    p = sp.add_parser("sounds"); p.add_argument("ref"); p.add_argument("--video"); p.add_argument("--licence", required=True, choices=["own", "licensed", "reference-only"]); p.add_argument("--types"); p.add_argument("--min-db", type=float, default=-40); p.set_defaults(f=cmd_sounds)
    p = sp.add_parser("pack"); p.add_argument("folder"); p.add_argument("--licence", required=True, choices=["own", "licensed", "reference-only"]); p.add_argument("--name"); p.set_defaults(f=cmd_pack)
    p = sp.add_parser("style"); p.add_argument("card"); p.add_argument("--name", required=True); p.add_argument("--from", dest="from_refs"); p.set_defaults(f=cmd_style)
    p = sp.add_parser("list"); p.add_argument("what", nargs="?"); p.set_defaults(f=cmd_list)
    p = sp.add_parser("find"); p.add_argument("query"); p.set_defaults(f=cmd_find)
    p = sp.add_parser("show"); p.add_argument("ref"); p.set_defaults(f=cmd_show)
    p = sp.add_parser("kit"); p.add_argument("--for", dest="moves"); p.add_argument("--types"); p.add_argument("--out", required=True); p.add_argument("--include-reference-only", action="store_true"); p.set_defaults(f=cmd_kit)
    p = sp.add_parser("forget"); p.add_argument("ref"); p.set_defaults(f=cmd_forget)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
