# Captions

Most people watch on mute, so captions carry the video. Pick one system per edit, or follow the style card.

## Timing (both systems)

- Get word timings with `scripts/transcribe.py` (word-level JSON).
- Text lands 100 to 300 ms before the word, or exactly on it for hard-cut styles.
- Sync within 2 frames. Check with stills at each word start.
- Keep text out of platform UI: the bottom 18% and the right edge on 9:16.

## System 1: Minimal kinetic

Clean, editorial, fast.
- Every word pops on hard, on the frame it is said. No fade, slide or scale.
- **Small words:** lowercase geometric sans (Poppins Medium or similar), about 24 to 30 px at 1080 wide, spread wide on one line in the top third or either side of the subject.
- **One hero per sentence:** heavy condensed caps (Bebas Neue or similar), 12 to 25% of frame height, centre or lower third, or behind the subject with a cut-out.
- **Colour:** white on dark footage, one accent (for example #E5141F) on bright footage and off-white cards.
- **Whitespace cards:** off-white (#F2F1EF) with one cut-out object and tiny accent words either side.
- **Devices:** place-and-date labels in italic serif, route maps, number counters that tick fast then land, one highlighter scribble per film, a full accent "breath" card, a signature end card.
- **Sound:** a sub boom only on hero reveals, the same hit every time.
- Wrong if it has two heroes, strikethroughs, scale pops or glows.

## System 2: Premium two-weight

Calm and warm, for talking heads and podcasts.
- 6 to 8 words per page, one clause per page, one special phrase per page.
- **Filler:** one sans family at weight 300 to 400, about 34 px on 1080x1920, in the tinted white.
- **Special:** same family at 600 to 700, 2.5 to 3.5x the filler size, in the accent colour.
- Centred at 44 to 66% of frame height (on the chest).
- Words build one by one into pre-laid-out slots: blur to sharp, opacity 0 to 1, a slight rise, 6 to 8 frames, ease-out.
- Layout patterns: thin lead-in over a BIG phrase over a thin tail; special word in a dark highlight box; underline sweep on the word; boxed caps card; name pill.
- Transitional lines ("what does that mean?") stay as plain subtitles, a breather between designed scenes.
- Hide A-roll captions during full-screen scenes.

## Hook text

- The topic word is on screen by 0.5 s.
- On a talking head, put the speaker in the upper half and the hook in the lower half: the strongest phrase in special style, the rest in filler around it.
- Name the speaker once in the first second: a clean label bottom-left with name and role.

## Building them

- Fast and exact: `scripts/captions.py words.json --style premium|kinetic|pop|clean --accent "#HEX" --burn in.mp4 out.mp4`. It pages the words, picks one hero word per page (or use `--hero` / `"hero": true` in words.json), measures every word so layouts centre properly, and writes an .ass file with the animation baked in.
  - `premium` is System 2, `kinetic` is System 1, `pop` is the bold word-by-word highlight for fast social edits, `clean` is calm subtitles.
  - Check stills at word starts: `ffmpeg -i out.mp4 -ss 2.4 -frames:v 1 check.png` (put -ss after -i so captions stay in time).
- Fully designed pages (highlight boxes, underline sweeps, name pills): build them in HTML and render with `scripts/render_motion.py --alpha`, then lay them over the footage.
- Fonts: free open-licence fonts only (Google Fonts). Bundle the files with the project.
