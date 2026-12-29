---
name: prostylelab
description: Complete video editor, motion designer and sound designer with a memory. Learns any creator's style from their videos frame by frame and sound by sound, stores it, and edits the user's clips in it. Handles reels, ads, talking heads, podcasts, launch and promo films from a script, captions, colour, sound, beat cuts and delivery. Use for "make a promo from these references and this script", "edit this like that", "copy this style", "break down this video", "storyboard", "caption this", "motion video", "cut to the beat", "make it vertical", "finish my edit", "podcast to reel". By Md Sabuj - Founder, Projoss.com
license: MIT
metadata:
  author: "Md Sabuj - Founder, Projoss.com"
compatibility: Requires ffmpeg, ffprobe, Python 3, numpy, pillow, opencv-python, faster-whisper, and playwright (Chromium).
---

# ProStyleLab

**By Md Sabuj - Founder, [Projoss.com](https://projoss.com/)**

ProStyleLab turns your AI coding agent into a full editing studio. Give it any reference (a reel, an ad, a motion film, a podcast clip, a trailer) and it learns how it's made frame by frame and sound by sound, saves that in its **library** (breakdowns, style cards, sound kits), and makes the user's video to the same standard. It remembers everything it has learned, so the next job starts from what it already knows. It also works with no reference, from a brief alone.

It edits by writing and running code: ffmpeg for footage, Python for analysis and sound, HTML for motion design filmed frame by frame. It shows stills first and renders after a yes.

## Hard rules

1. **Copy the craft, never the content.** Learn rhythm, type, colour, motion and sound from a reference. Never reuse its footage, music, logos or voice. Sounds cut from a reference go into a render only when the user owns or licensed that reference; otherwise they are `reference-only` and teach timing and type.
2. **The references are the spec.** Build only what they show. A need no reference covers takes the closest reference pattern, named in one line. Never invent styles, colours, transitions, sounds or layouts.
3. **Stills before renders.** Storyboard or key frames first, then wait for a yes. Renders are slow and cost usage. If the user asks for no back and forth, compare the stills to the reference frames yourself (`compare.py`), fix mismatches, and keep going.
4. **Never cut or retime a finished edit** handed over for polish, unless asked. Polish inside its frames.
5. **No paid AI generation without a go-ahead.** Write the prompt, model and cost first, then wait.
6. **Nothing that looks AI-made.** No glows, sparkles, lens flares, gradient washes, bouncing text, two hero words in one line, synthetic beeps, or website screenshots used as UI. Restraint is the premium.
7. **Real, licensed assets only:** the user's footage, licensed stock and music, official brand assets, free open-licence fonts, and graphics you build with HTML/CSS. Never a public figure's photo from the web. Never draw a brand's logo; use the official file. Never mock up a fake version of a real product or site.
8. **Measure, don't guess.** Every claim about a reference comes from `breakdown.py`, `analyze.py`, frames or the transcript.
9. **No repeats.** No B-roll clip twice, no sound effect twice (except the one hero hit).

## Pick the mode

| The user wants | Mode | Read |
|---|---|---|
| "Edit my clips like this video" | **A. ProStyleLab** (default) | `01-learn-a-style`, then the build files |
| "Break down / learn this style" | **B. Learn a style** | `01-learn-a-style` |
| "Launch / product / motion / explainer video" | **C. Motion film** | `02-storyboard`, `04-motion` |
| "Podcast / talking clip into a reel" | **D. Talking-head short** | `05-talking-head`, `03-captions` |
| "Music edit, hype reel, cut to the beat" | **E. Beat edit** | `07-sound`, `04-motion` |
| "Polish / grade / caption / mix my edit" | **F. Finish** | `06-colour`, `07-sound`, `03-captions` |
| "Promo from these references + this script / voiceover" | **G. Reference spec** | `09-reference-spec` |

All files are in `references/`. Always finish with `references/08-deliver.md`.

## Toolkit

*(Run `scripts/...` from this skill's directory — `<skill_dir>/scripts/...` — while keeping input/output paths like `work/` and `edit.json` in the user's current project directory.)*

| Job | Command |
|---|---|
| **Check memory first** | `python3 scripts/library.py find "<words>"` / `list` / `show <id>` |
| Measure any video | `python3 scripts/analyze.py ref.mp4 --out work/ref` → style.json, contact sheet, style card draft |
| **Break down frame by frame** | `python3 scripts/breakdown.py ref.mp4 --out work/refA --fps 10 --role motion,sound --transcribe` → 10 fps sheets, every visual change named, every sound event typed and paired with the move it lands on, spectrogram, timeline |
| **Remember it** | `library.py add work/refA --name ... --role ... --tags ...`; `library.py sounds <id> --licence own\|licensed\|reference-only`; `library.py pack ~/sounds --licence licensed`; `library.py style card.md --name ...` |
| **Sound kit for a move** | `library.py kit --for cut,zoom-or-scale --types whoosh,hit --out work/kit` |
| **Script → timed shot list** | `python3 scripts/shotlist.py script.txt --voice vo.wav --out work/plan --refs <ids>` → every line and card timed to its words, readability checked |
| **Stills vs reference** | `python3 scripts/compare.py draft.mp4 ref.mp4 --auto 6 --out work/compare` → side-by-side sheet with brightness, contrast, saturation, accent, type size and focus flagged |
| **Stems** | `python3 scripts/stems.py --length final.mp4 --voice vo.wav --cues cues.csv [--music m.mp3] --out work/stems` → voice, sfx, music, mix WAVs + levels |
| **Listen back** | `python3 scripts/listen.py final.mp4 --script script.txt --shotlist work/plan/shotlist.json` → per-line clarity and sync with Whisper |
| Transcribe | `python3 scripts/transcribe.py clip.mp4 --out work` → words.json, captions.srt |
| Captions | `python3 scripts/captions.py words.json --style premium\|kinetic\|pop\|clean --burn in.mp4 out.mp4` |
| Cut dead air | `python3 scripts/cut_silence.py talk.mp4 cut.mp4 --map work/words.json` |
| Vertical / any ratio | `python3 scripts/reframe.py wide.mp4 tall.mp4` (smart follow, `--mode blur`, `--x 0.4`) |
| Beats and hits | `python3 scripts/beats.py song.mp3 --every 2` → BPM, beats, bars, hits, cut points |
| Motion design | `python3 scripts/render_motion.py scene.html out.mp4` (`--sheet 12` stills, `--alpha` overlay) |
| Sound effects | `python3 scripts/sfx.py video.mp4 cues.csv out.mp4` |
| Colour grade | `python3 scripts/make_lut.py --out grade.cube`, then `-vf lut3d=grade.cube` |
| Master | `bash scripts/master.sh in.mp4 out.mp4` → -14 LUFS, true peak -1.5 dB |
| **Assemble everything** | `python3 scripts/build.py edit.json` (`--stills 6` to approve, `--preview` fast draft) |
| Quality gate | `python3 scripts/qa.py final.mp4` → PASS / WARN / FAIL per check, frame sheet with UI zones |
| Cover / thumbnail | `python3 scripts/thumbnail.py final.mp4 --title "I made *$3k* in a week"` |

**`build.py` is the spine.** Write the whole edit as one `edit.json` (clips with in/out, speed, fit, camera move and transition; overlays; LUT; captions; music with ducking; sound cues; master) and render it in one command. Every note becomes a change to that file and a re-run. Full example: `examples/edit.json` and `examples/cues.csv`.

**Ready looks** in `styles/`: premium talking head, minimal kinetic, hype beat, clean documentary. Use one directly, or start from the closest when learning a new reference.

**Motion scenes** in `assets/motion/`: `starter.html` (word build, hero word, box transition, counter, end card), `lower-third.html` (name label, render with `--alpha`), `quote.html` (quote card), `phone-ui.html` (product UI built in HTML, counting balance, button press).

## Setup (once per session)

```bash
which ffmpeg ffprobe || (apt-get install -y ffmpeg || brew install ffmpeg)
pip install numpy pillow opencv-python faster-whisper playwright && playwright install chromium
```
Add `--break-system-packages` to pip if needed. Install only what the job uses. If a site can't be reached, don't try other download routes: ask the user to attach the file.

## A. ProStyleLab: the default workflow

1. **Collect.** Check the library first (`library.py find`). Then one to ten references plus the user's clips, each with a role (what to take from it). Ask platform and length if missing (default 9:16, 1080x1920, 30 fps, 30 to 60 s).
2. **Measure each reference** with `analyze.py` and `breakdown.py` (10 fps frames, every sound paired with its move), transcribe it if it has speech, and store it with `library.py add`.
3. **Read it like an editor.** Study the contact sheet and key frames. Fill the style card (`references/style-card-template.md`): cuts, captions, type, colour, motion moves, transitions, sound, structure, 6 to 10 rules.
4. **Confirm the style card** with the user in a few lines. This saves the most rework.
5. **Plan.** Transcribe the user's clips, pick the strongest takes, write a shot list: time, footage, caption, move, sound cue.
6. **Storyboard** 4 to 6 key frames as stills. Wait for a yes.
7. **Build** with `build.py`: prepare the parts first (silence cuts, beat points, motion overlays with `render_motion.py --alpha`, transcript), write `edit.json`, approve `--stills`, then render. Every note is an edit to the plan and a re-run.
8. **Check** with `qa.py` until it says PASS, look at its frame sheet, make the cover with `thumbnail.py`, and deliver with `references/08-deliver.md`.

Save confirmed style cards with `library.py style` (and shared presets in `styles/`) so "edit it like last time" is one sentence.

## Memory: the library

ProStyleLab keeps what it learns in a library: `$PROSTYLELAB_LIBRARY`, else `./prostylelab-library` in the project, else `~/.prostylelab/library`. Point it at a folder that survives the session (the user's project or a connected folder) and tell the user where it is once.

- **Start every job** with `library.py find` for the brand, the style words and the reference names. Reuse stored breakdowns, style cards and kits instead of redoing them, and say so in one line.
- **After every breakdown**, `library.py add` it with its role and tags.
- **After every confirmed style**, `library.py style` it.
- **Sounds** are stored by type (hit, sub, whoosh, riser, click, tick, swell, tonal) and by the move they land on, with a licence. Only `own` and `licensed` sounds reach a render.
- `library.py forget <id>` when the user asks to drop something.

## Quality bar (check every item before delivery)

- [ ] Frame 1 hooks: movement, a face or a bold word, and the topic word by 0.5 s
- [ ] Captions land within 2 frames of the word, one hero word per page, clear of platform UI
- [ ] Every cut sits on a beat, a word, or a deliberate move; pace matches the style card
- [ ] One accent colour, one type family, two weights
- [ ] No clip or sound effect repeated (except the hero hit), no dead air over 0.4 s in talk
- [ ] Voice on top, music ducked under it, -14 LUFS, true peak under -1 dB
- [ ] 1080p, checked on a frame sheet of the whole video and one still per caption page
- [ ] Nothing from the reference's footage, music or branding in the output
- [ ] With a script: every line lands on its word (`listen.py` 85%+ clear, drift under 0.12 s), every card readable, logo moment once at the end
- [ ] With references: stills checked side by side (`compare.py`), every move has the sound type the reference uses for it

## Files

- `references/01-learn-a-style.md` break down any edit into a style card
- `references/02-storyboard.md` brief, hook, retention arc, real UI, key frames
- `references/03-captions.md` caption systems and the caption tool
- `references/04-motion.md` box transitions, seams, scene types, easing, the motion engine
- `references/05-talking-head.md` talking heads and podcasts: cut, reframe, caption, plan
- `references/06-colour.md` palette from footage and the LUT grade
- `references/07-sound.md` cue sheets, beats, effects, ducking, mastering
- `references/08-deliver.md` render settings, final checks, thumbnails, posting copy
- `references/09-reference-spec.md` promo from references + script: roles, breakdown, sound-to-motion map, line-by-line sync, compare, stems, listen
- `references/style-card-template.md` the style card format
- `styles/` four ready-made style cards
- `examples/` a full `edit.json` and `cues.csv`
- `scripts/` the tools in the table above, `assets/motion/` four motion scenes
