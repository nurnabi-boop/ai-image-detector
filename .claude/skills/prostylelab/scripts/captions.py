#!/usr/bin/env python3
"""Animated captions from a word-level transcript, as an .ass file ready to burn in.

Usage:
  python3 captions.py words.json --style premium --out captions.ass
  python3 captions.py words.json --style pop --burn in.mp4 out.mp4
  python3 captions.py words.json --style kinetic --accent "#E5141F" --hero "money,free"

Styles
  premium  two-weight build-on: thin filler words, one big accent phrase, blur-to-sharp rise
  kinetic  minimal: small lowercase words pop on hard, one heavy condensed hero word
  pop      bold word-by-word: page of 1-3 caps words, the spoken word lights up in the accent
  clean    calm sentence subtitles, safe from platform UI

Hero words: mark them in words.json with "hero": true, pass --hero, or let the
script pick the strongest word per page (longest non-filler word).
Input words.json comes from transcribe.py: {"words": [{"word","start","end"}, ...]}.
"""
import argparse, json, os, re, subprocess, sys

from PIL import ImageFont

STOP = set("""a an the and or but so if of to in on at for with from by as is are was were be been am
i you he she it we they me my your our their this that these those do does did not no yes just
very really then than there here what when where who how why can will would could should have has
had its it's i'm you're we're don't can't im because about into over only also like get got make thing things""".split())

FONTS = {
    # name used in the .ass file, fontconfig pattern used to measure text
    "light": ("Poppins Light", "Poppins:light"),
    "medium": ("Poppins Medium", "Poppins:medium"),
    "semibold": ("Poppins", "Poppins:bold"),
    "bold": ("Poppins", "Poppins:bold"),
    "hero": ("Anton", "Anton"),
    "clean": ("Inter SemiBold", "Inter:semibold"),
}

STYLES = {
    "premium": dict(max_words=7, lead=0.08),
    "kinetic": dict(max_words=6, lead=0.0),
    "pop": dict(max_words=3, lead=0.05),
    "clean": dict(max_words=7, lead=0.05),
}


def font_file(pattern):
    try:
        return subprocess.run(["fc-match", "-f", "%{file}", pattern], capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return None


class Measure:
    """Width of text as libass will draw it (libass sizes fonts by ascent+descent)."""
    def __init__(self):
        self.cache = {}

    def width(self, kind, text, size):
        key = (kind, size)
        if key not in self.cache:
            path = font_file(FONTS[kind][1])
            f = ImageFont.truetype(path, 200) if path else ImageFont.load_default()
            asc, desc = f.getmetrics() if path else (10, 2)
            self.cache[key] = (f, size / (asc + desc))
        f, k = self.cache[key]
        return f.getlength(text) * k


def ass_colour(hexstr, alpha=0):
    h = hexstr.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def clean_word(w):
    return re.sub(r"\s+", " ", w).strip()


def bare(w):
    return re.sub(r"[^\w']", "", w.lower())


def paginate(words, max_words):
    pages, cur = [], []
    for i, w in enumerate(words):
        if cur and (w["start"] - cur[-1]["end"] > 0.5 or len(cur) >= max_words):
            pages.append(cur); cur = []
        cur.append(w)
        if w["word"].endswith((".", "?", "!")) or (w["word"].endswith(",") and len(cur) >= 3):
            pages.append(cur); cur = []
    if cur:
        pages.append(cur)
    return pages


def pick_hero(page, forced):
    for i, w in enumerate(page):
        if w.get("hero") or bare(w["word"]) in forced:
            return i
    best, score = None, 0
    for i, w in enumerate(page):
        b = bare(w["word"])
        if b in STOP or len(b) < 4:
            continue
        s = len(b) + (3 if any(c.isdigit() for c in b) else 0) + (2 if w["word"][:1].isupper() and i else 0)
        if s > score:
            best, score = i, s
    return best


def header(W, H):
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Poppins,60,&H00FFFFFF,&H00FFFFFF,&H64000000,&H96000000,0,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ev(start, end, text, layer=0):
    return f"Dialogue: {layer},{ts(start)},{ts(end)},Base,,0,0,0,,{text}"


def page_end(pages, pi, lead):
    page = pages[pi]
    end = page[-1]["end"] + 0.35
    if pi + 1 < len(pages):
        end = min(end + 0.6, pages[pi + 1][0]["start"] - lead)
    return max(end, page[-1]["end"])


def layout_line(m, items, y, W, gap):
    """items: list of (kind, text, size). Returns centre x for each, line centred."""
    widths = [m.width(k, t, s) for k, t, s in items]
    total = sum(widths) + gap * (len(items) - 1)
    x = (W - total) / 2
    out = []
    for w in widths:
        out.append(x + w / 2); x += w + gap
    return out


def style_premium(pages, a, m, W, H):
    fill_sz, hero_sz = round(H * 0.036), round(H * 0.092)
    white, acc = ass_colour(a.text_colour), ass_colour(a.accent)
    shadow = r"\bord0\shad3\4c&H000000&\4a&HA0&"
    lines_out = []
    forced = {bare(x) for x in a.hero}
    for pi, page in enumerate(pages):
        end = page_end(pages, pi, a.lead)
        hi = pick_hero(page, forced)
        rows = [page[:hi], [page[hi]], page[hi + 1:]] if hi is not None else [page]
        rows = [r for r in rows if r]
        heights = [hero_sz if hi is not None and r[0] is page[hi] else fill_sz for r in rows]
        y = H * a.y - sum(h * 1.15 for h in heights) / 2
        for r, h in zip(rows, heights):
            yc = y + h * 0.575
            is_hero = hi is not None and r[0] is page[hi]
            kind = "semibold" if is_hero else "light"
            size = hero_sz if is_hero else fill_sz
            texts = [clean_word(w["word"]) for w in r]
            if is_hero:
                while m.width(kind, texts[0], size) > W * 0.86 and size > fill_sz:
                    size -= 4
            xs = layout_line(m, [(kind, t, size) for t in texts], yc, W, size * 0.28)
            for w, t, x in zip(r, texts, xs):
                st = w["start"] - a.lead
                col = acc if is_hero else white
                fn = FONTS[kind][0]
                tag = (rf"{{\an5\move({x:.0f},{yc + h * 0.18:.0f},{x:.0f},{yc:.0f},0,240)\fn{fn}\fs{size}\b{1 if is_hero else 0}"
                       rf"\c{col}{shadow}\alpha&HFF&\blur10\t(0,240,0.6,\alpha&H00&\blur0)"
                       rf"\fad(0,140)}}")
                lines_out.append(ev(st, end, tag + t))
            y += h * 1.15
    return lines_out


def style_kinetic(pages, a, m, W, H):
    small, hero_base = round(H * 0.028), round(H * 0.15)
    white, acc = ass_colour(a.text_colour), ass_colour(a.accent)
    out = []
    forced = {bare(x) for x in a.hero}
    for pi, page in enumerate(pages):
        end = page_end(pages, pi, a.lead)
        hi = pick_hero(page, forced)
        smalls = [w for i, w in enumerate(page) if i != hi]
        texts = [clean_word(w["word"]).lower().strip(".,!?") for w in smalls]
        if texts:
            gap = small * 1.4
            xs = layout_line(m, [("medium", t, small) for t in texts], 0, W, gap)
            span = xs[-1] - xs[0] if len(xs) > 1 else 0
            if span and span < W * 0.62:  # spread wide, editorial
                c = W / 2
                xs = [c + (x - c) * (W * 0.62 / span) for x in xs]
            for w, t, x in zip(smalls, texts, xs):
                out.append(ev(w["start"] - a.lead, end,
                              rf"{{\an5\pos({x:.0f},{H * a.y_small:.0f})\fn{FONTS['medium'][0]}\fs{small}"
                              rf"\c{white}\bord0\shad2\4a&HB0&}}{t}"))
        if hi is not None:
            w = page[hi]
            t = clean_word(w["word"]).upper().strip(".,!?")
            size = hero_base
            while m.width("hero", t, size) > W * 0.88 and size > small * 2:
                size -= 6
            out.append(ev(w["start"] - a.lead, end,
                          rf"{{\an5\pos({W / 2:.0f},{H * a.y:.0f})\fn{FONTS['hero'][0]}\fs{size}"
                          rf"\c{acc if a.hero_accent else white}\bord0\shad4\4a&H90&}}{t}", layer=1))
    return out


def style_pop(pages, a, m, W, H):
    size = round(H * 0.056)
    white, acc = ass_colour(a.text_colour), ass_colour(a.accent)
    base = rf"\an5\pos({W / 2:.0f},{H * a.y:.0f})\fn{FONTS['bold'][0]}\fs{size}\b1\bord{size * 0.09:.1f}\3c&H101010&\shad0\q0"
    forced = {bare(x) for x in a.hero}
    out = []
    for pi, page in enumerate(pages):
        end = page_end(pages, pi, a.lead)
        for k, w in enumerate(page):
            st = w["start"] - a.lead
            en = page[k + 1]["start"] - a.lead if k + 1 < len(page) else end
            parts = []
            for j, x in enumerate(page):
                t = clean_word(x["word"]).upper()
                if j == k:
                    parts.append(rf"{{\c{acc}\fscx100\fscy100\t(0,90,\fscx112\fscy112)\t(90,180,\fscx106\fscy106)}}{t}")
                else:
                    parts.append(rf"{{\c{white}\fscx100\fscy100}}{t}")
            out.append(ev(st, en, "{" + base + "}" + " ".join(parts)))
    return out


def style_clean(pages, a, m, W, H):
    size = round(H * 0.030)
    white = ass_colour(a.text_colour)
    out = []
    for pi, page in enumerate(pages):
        end = page_end(pages, pi, a.lead)
        toks = [clean_word(w["word"]) for w in page]
        text = " ".join(toks)
        if m.width("clean", text, size) > W * 0.84 and len(toks) > 1:
            best = min(range(1, len(toks)), key=lambda i: abs(m.width("clean", " ".join(toks[:i]), size)
                                                           - m.width("clean", " ".join(toks[i:]), size)))
            text = " ".join(toks[:best]) + r"\N" + " ".join(toks[best:])
        out.append(ev(page[0]["start"] - a.lead, end,
                      rf"{{\an5\pos({W / 2:.0f},{H * a.y:.0f})\fn{FONTS['clean'][0]}\fs{size}\c{white}"
                      rf"\bord0\shad3\4a&H80&\fad(80,80)}}{text}"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words")
    ap.add_argument("--style", choices=list(STYLES), default="premium")
    ap.add_argument("--size", default="1080x1920", help="video size, WxH")
    ap.add_argument("--accent", default="#E5141F")
    ap.add_argument("--text-colour", default="#F4F1EC", help="tinted white for filler words")
    ap.add_argument("--hero", default="", help="comma-separated words to force as hero words")
    ap.add_argument("--no-hero-accent", dest="hero_accent", action="store_false")
    ap.add_argument("--y", type=float, default=None, help="vertical centre of captions, 0-1 of height")
    ap.add_argument("--lead", type=float, default=None, help="seconds captions land before the word")
    ap.add_argument("--max-words", type=int, default=None)
    ap.add_argument("--offset", type=float, default=0.0, help="shift all words by this many seconds")
    ap.add_argument("--out", default="captions.ass")
    ap.add_argument("--burn", nargs=2, metavar=("IN", "OUT"), help="burn into a video with ffmpeg")
    ap.add_argument("--fontsdir", default=None, help="folder with the font files, passed to ffmpeg")
    a = ap.parse_args()

    W, H = (int(v) for v in a.size.lower().split("x"))
    cfg = STYLES[a.style]
    a.lead = cfg["lead"] if a.lead is None else a.lead
    a.hero = [h for h in a.hero.split(",") if h.strip()]
    default_y = {"premium": 0.58, "kinetic": 0.50, "pop": 0.62, "clean": 0.74}[a.style]
    a.y = default_y if a.y is None else a.y
    a.y_small = 0.30

    data = json.load(open(a.words))
    words = [dict(w, start=w["start"] + a.offset, end=w["end"] + a.offset)
             for w in (data["words"] if isinstance(data, dict) else data) if clean_word(w["word"])]
    if not words:
        sys.exit("No words found in " + a.words)
    pages = paginate(words, a.max_words or cfg["max_words"])

    m = Measure()
    events = {"premium": style_premium, "kinetic": style_kinetic, "pop": style_pop,
              "clean": style_clean}[a.style](pages, a, m, W, H)
    with open(a.out, "w") as fh:
        fh.write(header(W, H) + "\n".join(events) + "\n")
    print(f"Wrote {a.out}: {len(pages)} caption pages, {len(events)} events, style {a.style}")

    missing = [n for n, p in FONTS.values() if not font_file(p) or n.split()[0].lower()
               not in os.path.basename(font_file(p) or "").lower()]
    if missing:
        print("Note: install these free Google Fonts for the intended look:", ", ".join(sorted(set(missing))))

    if a.burn:
        src, dst = a.burn
        vf = f"ass={a.out}" + (f":fontsdir={a.fontsdir}" if a.fontsdir else "")
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "17",
               "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", dst]
        subprocess.run(cmd, check=True)
        print("Burned captions into", dst)


if __name__ == "__main__":
    main()
