# Premium talking head

**Feel:** calm, warm, expensive. The speaker carries it; design supports, never competes.

- **Format:** 9:16, 1080x1920, 30 fps, 30–75 s
- **Cuts:** silence cut tight (`--gap 0.3 --pad 0.07`), jump cut every 2–4 s with a 4–8% punch-in to hide it, B-roll every 6–10 s for 1.5–3 s
- **Reframe:** speaker's eyes at 30–35% height, `reframe.py` smart mode
- **Captions:** `premium`, accent = one colour sampled from the footage (a jacket, a wall), filler in tinted white #F4F1EC
- **Hero words:** numbers, outcomes, names: mark 1 per sentence in words.json
- **Motion:** full-screen scene every 15–20 s (stat counter, quote card, UI build) from `assets/motion/`; transitions are cuts, one `blur` dissolve per film at most
- **Colour:** warm LUT at 0.7 mix, skin protected
- **Sound:** voice cleaned and on top, music at -20 dB ducked, soft whoosh pre-lapped into each full-screen scene, one sub hit on the biggest number
- **Rules:** never cover the face with text; no more than 8 words on screen; the first line on screen is the hook in under 0.5 s
