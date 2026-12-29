# Deliver

## Render

```bash
ffmpeg -i build.mp4 -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p \
  -r 30 -c:a aac -b:a 320k -movflags +faststart final_1080p.mp4
```
- 9:16 shorts: 1080x1920. Landscape: 1920x1080. Use `-preset slow` only when the user asks for best quality.
- Check a few stills first (`ffmpeg -ss T -i build.mp4 -frames:v 1 check.png`), then encode once.

## Final check

1. A 1-frame-per-second sheet of the whole video: `ffmpeg -i final.mp4 -vf "fps=1,scale=240:-1,tile=8x8" sheet.png`.
2. Full-resolution stills at every caption, transition and hero moment.
3. Loudness readout from `ebur128`.
4. Run the quality bar in `SKILL.md`.

## Stems and listen-back

- `python3 scripts/stems.py --length final.mp4 --voice vo.wav --cues cues.csv [--music m.mp3] --out work/stems` gives `voice.wav`, `sfx.wav`, `music.wav` and `mix.wav` on the final timeline, with their loudness in `stems.json`. Hand over the stems with the video when the user asks, and always for promos made from a script.
- `python3 scripts/listen.py final.mp4 --script script.txt --shotlist work/plan/shotlist.json` transcribes the final mix and checks every line is clear (85%+) and in sync (under 0.12 s).

## Thumbnail

Build from real frames only: cut out the subject (`rembg`), put the hero word in heavy condensed type behind or beside them, take product shots from a sharp frame, add one small brand mark. Dark backgrounds key cleanly. Export JPG under 3 MB.

## Posting copy

- Lead with the strongest claim or result, keep it short, and don't retell the video.
- For contests and bounties, read the official rules first: required hashtags, tags, deadline, judging, AI disclosure. Never imply the creator built the sponsor's product.
- Only use trending tags that fit the video.

## Rights

List every asset in the project notes with its source and licence. Nothing from a reference video (footage, music, logos, voice) ends up in the output.

## Tools

- `python3 scripts/qa.py final.mp4` checks size, fps, codec, loudness, true peak, dead air, black and frozen frames and the opening frame, and writes a frame sheet with the platform UI zones shaded. Fix every FAIL; explain any WARN you keep.
- `python3 scripts/thumbnail.py final.mp4 --candidates 6` shows the six strongest frames; then `--at <time> --title "..."` sets the cover, one *starred* accent word. Make a 1280x720 version with `--size 1280x720` for YouTube.
