# ProStyleLab

**By Md Sabuj - Founder, [Projoss.com](https://projoss.com/)**

**Learn any creator's edit. Style and cut your clips in it.**

ProStyleLab is a cross-platform AI skill (Claude Code, Claude apps, Antigravity, Cursor, Codex, and AgentSkills-compatible IDEs) that turns your agent into a video editor. Drop in a video you love, ProStyleLab measures how it's edited (cuts, captions, colour, motion, sound) and saves it as a style card. Then the agent edits your own clips in that style, with a storyboard first and a 1080p render at the end.

## What it does

- **Learns any style** from reference videos: cut rhythm, shot lengths, palette, motion, loudness and sound hits, measured, not guessed
- **Frame-by-frame breakdowns** at 10 fps, with every sound event typed (hit, whoosh, riser, click...) and paired with the move it lands on
- **A memory:** a library of references, breakdowns, style cards and sound kits that carries over from job to job
- **Promos from a script:** lines up your script with the voiceover word by word and builds a timed shot list, card by card
- **Checks itself:** puts its stills next to the reference frames, then listens back to the final mix with Whisper
- **Stems:** separate voice, effects and music tracks with every delivery
- **Edits anything:** reels, ads, talking heads, podcasts, launch films, motion explainers, music edits
- **Captions** in four animated styles: premium two-weight, minimal kinetic, bold pop, clean
- **Motion design** written as HTML and filmed frame-perfect to 1080p, with transparent overlays
- **Cuts to the beat** with BPM, bar and hit detection
- **Talking heads:** removes dead air, follows the speaker into 9:16, captions on the new timeline
- **Sound:** cue sheets, pre-lapped effects, ducking and a two-pass -14 LUFS master
- **Colour:** a warm cinematic LUT that protects skin, whites and brand colours
- **One-command builds:** the whole edit lives in one `edit.json`, so every note is a re-run
- **Quality gate:** checks loudness, peaks, dead air, black and frozen frames before anything ships
- **Delivery:** covers and thumbnails from the strongest frame, posting copy

## Install in Claude Code

**Easy way:** open a terminal in this folder (the one with `install.sh`) and run:

```bash
bash install.sh          # Mac / Linux
```

On Windows, double-click `install.bat`.

**By hand:** copy the `prostylelab` folder to `~/.claude/skills/prostylelab` (Windows: `%USERPROFILE%\.claude\skills\prostylelab`), or to `.claude/skills/prostylelab` inside one project.

Restart Claude Code, then type `/prostylelab`.

**Claude app:** compress the `prostylelab` folder into a zip and upload it under Customize > Skills (code execution must be on).

The library lives in `./prostylelab-library` (or `$PROSTYLELAB_LIBRARY`, or `~/.prostylelab/library`). Keep it in your project so ProStyleLab remembers your references and sounds next time.

## Requirements

`ffmpeg`, Python 3 and these packages (or just ask your AI agent: "set up the prostylelab skill requirements"):

```bash
# Mac
brew install ffmpeg
# Windows
winget install Gyan.FFmpeg
# Ubuntu / Debian
sudo apt install ffmpeg

pip install numpy pillow opencv-python faster-whisper playwright
playwright install chromium
```

On Mac or Linux use `pip3`, and add `--break-system-packages` if pip refuses. On Windows, the final loudness master (`master.sh`) also needs bash: use Git Bash or WSL.

## Try it

> "Here's a reel I love and three of my clips. Edit my clips in its style. Storyboard first."

> "Break down this video and save the style as 'clean-kinetic'."

> "Turn this 10-minute podcast into a 60-second 9:16 short."

> "Ref A for motion, ref B for sound, ref C for the logo ending. Here's my script and voiceover. Build the promo, no back and forth."

## Scripts

| Script | What it does |
|---|---|
| `analyze.py` | Measures any video into a style card draft and contact sheet |
| `transcribe.py` | Word-level transcript (JSON, TXT, SRT) |
| `captions.py` | Animated captions in four styles, burned in with one command |
| `cut_silence.py` | Removes pauses and remaps the transcript to the new cut |
| `reframe.py` | Smart vertical reframing that follows the subject |
| `beats.py` | Tempo, beats, bars, hits and cut points from any song |
| `render_motion.py` | Films an HTML motion design frame by frame (video, stills, alpha) |
| `sfx.py` | Places sound effects from a cue sheet and mixes them |
| `make_lut.py` | Builds the cinematic grade as a .cube LUT |
| `master.sh` | Two-pass loudness master to -14 LUFS, true peak -1.5 dB |
| `build.py` | Assembles the whole edit from one `edit.json`: clips, transitions, moves, overlays, grade, captions, music, effects, master |
| `qa.py` | Quality gate: PASS / WARN / FAIL on size, loudness, peaks, dead air, black and frozen frames |
| `thumbnail.py` | Finds the strongest frame and sets a cover title |
| `breakdown.py` | Frame-by-frame breakdown at 10 fps: every visual change named, every sound typed and paired with its move, spectrogram and timeline |
| `library.py` | ProStyleLab's memory: stores references, breakdowns, style cards and sounds (with licences), searches them, builds sound kits |
| `shotlist.py` | Script + voiceover to a timed shot list, every card landing on its word, readability checked |
| `compare.py` | Your stills next to the reference frames, with colour, type size and focus differences flagged |
| `stems.py` | Voice, effects, music and mix as separate tracks, with levels |
| `listen.py` | Listens to the final mix with Whisper and checks every line is clear and in sync |

Also inside: four ready-made looks in `styles/`, four motion scenes in `assets/motion/`, and a full example plan in `examples/`.

## Rules ProStyleLab follows

Copy the craft, never the content. Stills before renders. No paid AI generation without a go-ahead. Nothing that looks AI-made. Real, licensed assets only.

## About & Author

Maintained and customized by **Md Sabuj** — Founder & CEO of [**Projoss**](https://projoss.com/), a web design, development, and digital marketing agency based in Banani, Dhaka, Bangladesh.

- **Portfolio:** https://projoss.com/sabuj/
- **Website:** https://projoss.com/
- **Email:** contact@projoss.com

## Licence

MIT. Fonts, music and footage you use with it keep their own licences.

Based on the MIT-licensed [Recut](https://github.com/Romeoonchain/recut) project by @Romeo_Onchain. An independent project, not made or endorsed by Anthropic.
