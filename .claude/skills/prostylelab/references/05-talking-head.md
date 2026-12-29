# Talking-head and podcast shorts

Raw talking footage in, a premium 9:16 short out. The user plans, the agent builds.

## Rule book

1. **Screen mix:** about 57% A-roll with text, 24% B-roll, 18% full-screen design.
2. **Open moving:** frame 0 at about 117% scale, pulling back to 100%, with a barely audible whoosh tail.
3. **Name the speaker** in the first second, bottom-left, once per speaker.
4. **Topic word on screen by 0.5 s.**
5. **First designed picture by about 2 s:** the hook's payoff made literal.
6. **One caption page = one clause,** with one special phrase.
7. **Captions on the chest,** 44 to 66% of frame height.
8. **Words build one by one,** timed to the voice.

## 1. Transcribe, cut, reframe

```bash
python3 scripts/transcribe.py raw.mp4 --out work
ffmpeg -i raw.mp4 -af silencedetect=noise=-35dB:d=0.35 -f null - 2> silences.txt
```
- Remove silences longer than 0.35 s, keeping a 60 to 100 ms pad. Remove filler, false starts and repeats (keep the last clean take). Trim to the target length, keeping question-then-answer structure.
- Write the cut list as `edl.json`, render `rough.mp4`, then re-time the transcript.
- Reframe to 9:16: detect the face per frame (mediapipe or OpenCV), keep the nose on the vertical centre line, smooth with an exponential moving average plus a dead-zone, and hard-cut the crop on speaker changes. Output 1080x1920 at 30 fps.
- Number the lines L01, L02 ... with start and end times.

## 2. Planning document (checkpoint)

A page or doc with the script line by line on one side and an empty "what goes on screen" box beside each line, plus the palette and font choice at the top. The user fills it in plain words. If they say "you plan it", draft it with the patterns below and still show it before building.

Typical rhythm: hook (A-roll + text) → B-roll with selectors → full-screen scene → A-roll transition → B-roll with design → A-roll → illustrated scene → B-roll with text → the opening scene returning with a change → end on A-roll.

## 3. Palette from the footage

Pick one accent source in the footage (a lamp, a shirt, a wall). From it make four roles and keep them for the whole edit:
- **specials:** a bright, vibrant version of the accent
- **shapes:** a dark, rich version
- **text:** white tinted toward the accent
- **ground:** black tinted toward the accent

A brand colour can replace the footage accent through the same four roles.

## 4. Assets

List every asset by type (images, B-roll, icons, illustrations). Use the user's footage, licensed stock or graphics you build. Generate only with approval.

## 5. Build

Captions and hooks for the whole video → B-roll scenes → each full-screen scene → final render with the voice in sync. Each scene is its own component with a still for review. Then a captions pass: sync within 2 frames, clean line breaks, no collisions.

## 6. Review (checkpoint), then sound

Apply the user's notes, then follow `07-sound.md`.

## Tools

- Cut dead air: `scripts/cut_silence.py talk.mp4 cut.mp4 --map words.json` (writes the cut, an edit list, and the words moved onto the new timeline for captions). Tighter: `--gap 0.25 --pad 0.06`.
- Vertical: `scripts/reframe.py wide.mp4 vertical.mp4` follows the speaker with slow, eased moves and holds still when they hold still. `--mode blur` keeps the whole frame on a blurred fill, `--x 0.4` locks the crop.
- Captions: `scripts/captions.py words.cut.json --style premium --burn vertical.mp4 captioned.mp4`.
