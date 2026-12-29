# Colour

## Match the reference

`scripts/analyze.py` reports the reference palette, brightness and saturation. Grade the user's footage toward those numbers, and pick caption colours from the palette.

## The warm cinematic grade

Build it as a 33-point .cube LUT:

```bash
python3 scripts/make_lut.py --out grade.cube            # default recipe
python3 scripts/make_lut.py --out grade.cube --warmth 0.6 --contrast 0.25
```

Recipe (defaults):
- S-curve: 0.32 blend toward smoothstep.
- Split tone: highlights +(0.040, 0.014, -0.034), shadows +(-0.020, 0.008, 0.026).
- Saturation: skin hues up about 16%, greens down about 12%.
- Gamma 0.95 to protect dark skin.
- Neutral brights (white cards, white text) and pure graphic colours (saturation above 0.72) map to themselves, so designs stay exact.

Apply only to live-action time ranges:

```bash
ffmpeg -i in.mp4 -vf "lut3d=grade.cube:enable='between(t,0,4.2)+between(t,6.1,12)'" -c:a copy graded.mp4
```

Never grade black-and-white flashbacks, UI walkthroughs, whitespace cards or end cards.

## Checks

- Compare stills before and after at the same timestamps, side by side.
- Skin looks natural on every skin tone; nothing goes orange or grey.
- Whites stay white, brand colours stay exact.
