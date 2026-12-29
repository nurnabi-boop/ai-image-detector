# Motion

Every cut is a move or a beat, never random.

## Principles

1. One idea per beat, one action at a time, readable before short.
2. Scenes run in whole beats of the music (find them with `scripts/beats.py`).
3. One transition family repeated as the film's signature.
4. A setup that pays off: bring a scene back near the end with a change.
5. 3 to 5 key actions must land on a real sound.
6. Easing: ease-out entrances 6 to 10 frames, ease-in exits 4 to 6 frames, easeInOutCubic for moves. Never linear.

## Box transitions (signature move)

Use at every seam where a flat card meets full-screen footage.
- **Grow:** the next shot grows from a box or icon on the card to full frame over 6 to 8 frames.
- **Shrink:** the outgoing shot shrinks into a box or dot on the next frame over 7 to 8 frames.
- **Rise:** a box slides up about 260 px with ease-out over 6 frames, fading in over the first 3.
- Interpolate the corner radius with the size. Cover-crop the footage to the box's aspect.
- Story matches land hardest: cash bursting from a wallet icon, a bike from a coin, an aerial from a phone screen.
- Find a box's rectangle on the boundary frame as the largest connected area that differs from the background colour, then check by eye.

## Other seams

Hard cut on a word · match cut on shape or motion · whip pan with motion blur · drop and rise · spin · gradient light-band wipe · blur dissolve · zoom through an object.

## Full-screen scene types

On a tinted-white background with soft shadows and blurred depth at the edges:
1. **Two-object alignment:** an object with a cast shadow on one side, a short line of text on the other.
2. **Graphs and numbers:** a counter or bar graph with clean text above. Use for increases and decreases. A threshold line that gets broken is a great payoff.
3. **Real elements:** real images or clips snapping in with a clean stroke, laid out around a centred line of text.
4. **One centred object:** a single element with a cast shadow, or a clean illustration that makes a phrase literal.

## B-roll treatments

Footage with texture and darkened edges plus centred text · a hand-drawn arrow pointing at the subject with a short label · thin corner brackets tracking the subject with a label · a circle stroke around the subject with text inside.

## Camera

Open already moving (start at about 117% and pull back to 100% over the first second). Punch in 8 to 12% on emphasis words. Slow pans carry text in and out.

## Tools

- ffmpeg filters for cuts, crops, scales, overlays and simple moves.
- Python (numpy + Pillow or OpenCV) frame scripts for box transitions and anything per-frame: decode to raw RGB, change frames, pipe to x264.
- HTML/CSS for designed type and UI, filmed with `scripts/render_motion.py` (see below).
- Blender for 3D devices and camera moves, when the user has it.

## Building motion (the engine)

Design motion as a web page, then film it frame by frame:

1. Copy `assets/motion/starter.html`. It holds the house easings, a hard-on word build, one hero word, a box transition, a counter that ticks and lands, and an end card with a drawn rule. Each move is a CSS animation, and its delay is when it happens.
2. Storyboard stills: `python3 scripts/render_motion.py scene.html sheet.jpg --sheet 12` (or `--at 2.4` for one frame). Show them and wait for a yes.
3. Render: `python3 scripts/render_motion.py scene.html out.mp4 --fps 30` (add `--audio track.wav`). Use `--alpha` for a transparent ProRes .mov to lay over footage.

The page runs on a virtual clock, so CSS animations, GSAP, canvas and three.js all render frame-perfect at any speed. Anything drawn from code goes in `window.prostylelabSeek(t)`. Build real UI from HTML and CSS, never from website screenshots. Bring footage in with `<video>` only for stills; for moving footage, render the graphics with `--alpha` and composite in ffmpeg.
