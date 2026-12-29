# Sound

Sound is half of "premium". Generic sound effects are the clearest tell of a cheap or AI-made edit.

## Cue sheet

Before placing anything, write a cue sheet for the whole video:

| Time | What happens on screen | Sound | Level |
|---|---|---|---|
| 0.00 | opening pull-back | soft whoosh tail | -17 dB |
| 0.10 | name card lands | round pluck, short | -16 dB |
| 0.90 | hero word | sub hit | -10 dB |

Dense premium edits run 10 to 15 cues per 10 s. Minimal kinetic edits run fewer, sharper cues. Match the reference's density from `style.json` and its onsets.

## Rules

- Sound only what matters: cuts on reveals, hero words, boxes landing, counters stopping, transitions.
- Real recorded sounds only, from licensed libraries or the user's own recordings. Never synthetic beeps.
- No sound effect twice in one video, except the one hero hit, which repeats on purpose.
- Use the footage's own location sound first (a street, a market, a room), then real ambience from the right kind of place.
- Pre-lap: start an approaching sound under the end of the previous shot.
- Leave one quiet beat before the biggest reveal.

## Learn the sound design from a reference

`scripts/breakdown.py ref.mp4 --out work/ref` lists every sound event with its type (hit, sub, whoosh, riser, click, tick, swell, tonal), its level and how many ms its peak sits from the move it lands on. `summary.sound_for_motion` is the measured rule: which sound goes with which kind of move. Use the same type, offset and level for the same kind of move in the new edit, with sounds the user owns (`library.py kit --for cut --out work/kit`). Every text reveal, word pop, typed character, tap, click, send, camera move, transition and logo hit gets its own matched sound.

## Music

No music unless the user provides it or picks one.


- Offer 5 to 10 licensed candidates matching the reference's genre and tempo, with 10-second previews. The user picks.
- Cut on its beats: `scripts/beats.py song.mp3 --every 2` gives BPM, beats, bar starts, the strongest hits and cut points. Land hero cuts on bar starts and hits, fast runs on every beat.

## Mix

```bash
# clean the voice
-af "highpass=f=80,acompressor=threshold=0.1:ratio=3:attack=10:release=150,deesser"
# duck music under voice
-filter_complex "[music][voice]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[ducked];[ducked][voice]amix=inputs=2:normalize=0"
```

Placing effects: write the cue sheet as `cues.csv` (time,file,gain_db,fade_ms,note) and run `scripts/sfx.py video.mp4 cues.csv out.mp4`. It lines up each sound's loudest point with its cue (so whooshes pre-lap into the cut), fades every edge, warns on repeats and mixes under the existing audio. For a quick pass, `--auto-cuts style.json --kit sounds/` puts one sound on every cut of the user's edit.

## Master

`scripts/master.sh in.mp4 out.mp4` runs: high-pass 28 Hz, gentle compression, two-pass loudness to -14 LUFS with true peak -1.5 dB, and a limiter. Check with:

```bash
ffmpeg -i out.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -12
```
