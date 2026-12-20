# PolarPrism interface design

Status: chosen on 2026-12-20. The screens are built in Kivy. No layout, colour or
control comes from the earlier pygame screens.

## What was compared

The design board (`design/board.py`) drew the home screen with data from
`sailing_logs/sailing_20260707_225337.jsonl`. It rendered three styles (Dark glass,
Flight deck, Daylight) and two layouts (rose centred, horizontal compass strip),
each in a day palette and a night palette. Run `python -m design.board --shots
design/out` to regenerate the images; they are not kept in the repository.

## Choices

- **Layout:** rose centred. The boat sits in the middle with its bow up, one tile
  fills each corner, and the advice strip runs along the bottom.
- **Style:** dark glass. Panels have 14 px corners at the reference size, a soft
  shadow and pointers with a faint glow.
- **Palettes:** Day, Dusk, Night and Sunlight, defined in `ui/palette.py`. Night is
  red and amber on black.
- **Type:** B612 Regular and Bold, bundled in `assets/fonts/b612/` under the SIL
  Open Font License (`OFL.txt` is beside the font files).
- **Scale:** the reference window is 800x480. The scale factor is the smaller of
  width/800 and height/480, clamped to 0.5..3. A touch target is 56 px times the
  factor and never under 44 px (`ui/tokens.py`).

## Rules every screen follows

- Angles relative to the bow are signed; positive is starboard.
- Every pointer carries a letter: `T` true wind, `A` apparent wind, `C` course
  over ground, `W` waypoint, `S` and `P` mark a layline by the tack it serves.
- A wind angle prints its side as a word (`132 S`), never as a sign or a colour.
- A value older than the stale limit reads `---` and its label dims.
- No action needs a gesture. Every action also has a keyboard key.
- Needles ease to a new value over 0.35 s, a page slides in over 0.22 s, and a
  button lights for 0.18 s when pressed (`MOTION` in `ui/tokens.py`).

## Screens

| Screen | Answers the question | Built in |
|---|---|---|
| Sail | How are we sailing right now? | `ui/pages/sail.py` |
| Race | When do we start, and where is the line? | later phase |
| Chart | Where are we, and where are we going? | later phase |
| Wind | What has the wind been doing? | later phase |
| Setup | Logging, polar builder, replay, diagnostics, settings | later phase |
