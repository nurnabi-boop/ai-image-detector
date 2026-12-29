# References are the spec: promo from references + script

Use this when the user gives references, a script (or a voiceover) and assets, and wants a promo, launch or explainer that copies the references' craft. The references decide every look, move and sound. Invent nothing the references don't show.

## 0. Check the library first

```bash
python3 scripts/library.py find "<brand or style words>"
python3 scripts/library.py list
```
If a reference, style card or sound kit is already stored, reuse it and say so in one line. Never re-break-down a reference that is already in the library unless the file changed.

## 1. Give every reference a role

Ask (or read from the brief) what to take from each file, and write it down:

| Ref | File | Take | Leave |
|---|---|---|---|
| A | fomo_launch.mp4 | motion, transitions, hero object | colours |
| B | ad_sound.mp4 | sound design | everything visual |
| C | end_card.mp4 | logo ending | — |

Roles: `motion`, `transitions`, `type`, `colour`, `pacing`, `sound`, `music-feel`, `logo-ending`, `ui`, `camera`. A reference only rules the roles it was given. If two references give the same role, the first listed wins.

## 2. Break each reference down

```bash
python3 scripts/breakdown.py ref.mp4 --out work/refA --fps 10 --role motion,transitions --transcribe
python3 scripts/analyze.py ref.mp4 --out work/refA      # cut rhythm, palette, loudness, contact sheet
python3 scripts/library.py add work/refA --name "<what it is>" --role motion,transitions --tags <words>
```
Then actually look: open `sheets/` (one row per second, 10 frames per row), `timeline.png`, `spectrogram.png` and full-size `frames/` at every event. Fill the "what you see" column in `breakdown.md` for every event, and note:
- every cut, transition, camera move and text animation, with its length in frames and easing
- colour palette (hexes), type family, size as % of frame height, weight, case, tracking
- how the hero object moves between scenes, and how the logo is revealed
- the sound for each event: its type, where its peak sits against the move (`offset_ms`), its level

`breakdown.json → summary.sound_for_motion` is the measured rule for which sound goes with which move. Confirm it by listening before relying on it.

## 3. Sounds: learn from the reference, use what the user owns

- If the user owns or licensed a reference (their own earlier video, a pack they bought), cut its sounds into the library:
  `python3 scripts/library.py sounds <ref-id> --video ref.mp4 --licence own`
- If not, store them `--licence reference-only`: they teach timing, type and level, and never go into a render. Find the matching type in the user's pack instead:
  `python3 scripts/library.py pack ~/sounds --licence licensed`
  `python3 scripts/library.py kit --for cut,zoom-or-scale --types whoosh,hit --out work/kit`
- No music unless the user provides it.

## 4. Script line by line

```bash
python3 scripts/shotlist.py script.txt --voice vo.wav --out work/plan --refs <ref-ids>
```
It transcribes the voiceover with Whisper, lines every script line up with its words, splits lines into readable cards (one idea, short stacked lines, `--max-words 4`), and times each card to land 0.06 s before its first word. Fix every "Check" line it prints: a skipped or reworded line, or a card held too short to read.

Story order, unless the script says otherwise: **hook → product → how it works → result → what's next (site, waitlist) → final call to action with the logo.** The logo moment happens once, on the last line.

## 5. Build only what the references show

- A script line that no reference covers takes the closest reference pattern, and the shot list says which in one line (`copies: refA 3.2–4.0 s, box grow`).
- One continuous world: every element grows out of or shrinks into the next. No dips to black, no dead hard cuts unless the reference does them.
- One hero object (usually the brand mark) carries the eye across every scene change, the way the reference's hero object does.
- Nothing static: slow drift on every hold, eased camera moves, no stop-start.
- Pace: slightly fast but smooth, with a short breath before key lines (result and call to action).
- Text: big type, one idea per card, the new word lights up in the accent colour, then settles to white.
- Real footage and real UI only: the user's clips, real captures of their site, official brand files. Never draw a brand's logo; use the official file (for Claude, the official mark and #D97757). Never mock up a fake version of a real product.

## 6. Sound design

- Every text reveal, word pop, typed character, tap, click, send, camera move, transition and logo hit gets its own sound, the same type the reference uses for that kind of move, placed at the reference's offset (whooshes peak on the move, usually 20 to 60 ms early).
- Effects sit above the music, music ducks under the voice, one hero hit (the same sample every time) for hero moments only, a short silence before key lines.
- Write it as `cues.csv` from the shot list and the library kit, then render stems:
  `python3 scripts/stems.py --length final.mp4 --voice vo.wav --cues cues.csv [--music song.mp3] --out work/stems`

## 7. Check against the references, then render

1. Stills at the busiest moments, side by side with the reference frames they copy:
   `python3 scripts/compare.py stills/ refA.mp4 --pairs 1.2:0.8,4.0:3.1 --out work/compare` (or `--auto 6` on a draft render). Fix every flag you agree with.
2. Full render at 1920x1080, 60 fps (4K only if asked), then `qa.py`.
3. Listen back: `python3 scripts/listen.py final.mp4 --script script.txt --shotlist work/plan/shotlist.json`. Every line should read 85%+ and drift under 0.12 s; if not, duck harder or move the effect masking it.

## 8. Deliver

The video, `voice.wav`, `sfx.wav` (and `music.wav` if used) and `mix.wav` from `stems.py`, a few lines on what changed, and a licensing note for any third-party footage, music or sound. Save the confirmed style: `python3 scripts/library.py style card.md --name <look> --from <ref-ids>`.

## Working without back and forth

When the user asks for it ("no back and forth", "just build it"):
- First message: a short breakdown of each reference and the shot list (line, time, what's on screen, sound, which reference it copies). Then start building without waiting.
- Ask only if something is truly ambiguous; otherwise state the assumption in one line and keep going.
- The stills check in step 7 replaces the user's approval: compare against the reference frames yourself and fix mismatches before the full render.
- Paid AI generation still needs a go-ahead, always.
