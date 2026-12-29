# Learn a style

Goal: turn one or more reference edits into a style card that another edit can follow. You are learning why the edit works, not copying it.

## 1. Collect

- At least 1 reference, ideally 5 to 10 from the same creator or series. More references give steadier rules.
- Prefer the creator's original upload over re-uploads.
- Put them in one folder. Note each source link in the style card.

## 2. Measure

Run for each reference:

```bash
python3 scripts/analyze.py ref.mp4 --out work/<slug>
python3 scripts/transcribe.py ref.mp4 --out work/<slug>
```

`style.json` gives you numbers: shots, average and median shot length, cuts per 10 s, the fastest stretch, palette hexes, brightness and saturation, motion level, loudness and speaking pace. `sheet.jpg` shows one frame per shot.

## 3. Look

Open the contact sheet, then pull frames around anything interesting:

```bash
ffmpeg -ss 3.2 -i ref.mp4 -frames:v 1 f_3.2.png        # one still
ffmpeg -ss 3 -t 1 -i ref.mp4 -vf "fps=15,scale=320:-1,tile=5x3" f_3s.png   # a second, frame by frame
```

For each shot write: time, what is on screen, the text, the move, the sound.

## 4. Study three things

1. **Design:** layouts, type, sizes, colours, effects, proportions.
2. **Animation logic:** types of move, timing in frames, speed, easing.
3. **Behaviour against the script:** when text lands relative to the word, which words get emphasis, when the screen type changes.

## 5. Write the rules

Turn what you saw into 6 to 10 numbered, measurable rules, for example:

- "Cuts every 0.6 to 0.9 s in the first 3 s, then every 1.5 to 2 s."
- "One hero word per sentence, heavy condensed caps, 18% of frame height, lower third."
- "Every seam between a white card and footage is a box grow over 7 frames."
- "Sub hit only on hero reveals, same sound each time."

Rules that can't be measured ("make it pop") are not rules.

## 6. Fill the style card

Use `style-card-template.md`. Then confirm it with the user in a few lines before editing with it.

## Common screen types to look for

Hook text, body captions, side-by-side text, B-roll with texture, image scenes with design, match cuts, two-object layouts, graphs and numbers, real elements in animation, one centred object, camera punch-ins, transitions, full-screen type cards, counters, maps, end card.

## Using several references

Rules that hold in most references are the style. Rules that appear once are a signature move: keep at most one or two.
