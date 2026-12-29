# Changelog

## Memory, breakdowns and script sync
- Memory: `library.py` stores references, breakdowns, style cards and sound kits between jobs, with licences on every sound
- `breakdown.py`: 10 fps frame-by-frame breakdowns; every visual change named; every sound event typed and paired with the move it lands on; spectrogram and timeline
- `shotlist.py`: script + voiceover to a timed, card-by-card shot list with readability and line checks
- `compare.py`: stills side by side with reference frames, differences flagged
- `stems.py`: separate voice, effects, music and mix tracks
- `listen.py`: Whisper listen-back of the final mix for clarity and sync
- New mode G and `references/09-reference-spec.md`: references are the spec, roles per reference, story order, one continuous world, no-back-and-forth process

## First release
- `build.py`: one-command assembly from `edit.json` (10 transitions, camera moves, overlays, grade, captions, ducked music, effects, master)
- `qa.py`: quality gate and frame sheet
- `thumbnail.py`: strongest-frame covers with titles
- `captions.py`: four animated caption styles
- `render_motion.py`: frame-perfect HTML motion design, stills and alpha
- `beats.py`, `cut_silence.py`, `reframe.py`, `sfx.py`
- `analyze.py`, `transcribe.py`, `make_lut.py`, `master.sh`
- Four style presets and four motion scenes
