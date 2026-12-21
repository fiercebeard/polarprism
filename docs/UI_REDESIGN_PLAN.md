# PolarPrism UI redesign plan

Status: proposed, not started. Written 2026-12-09 against `main` at `ffc2d19`. File paths are relative to the repo root.

## Goal

Rebuild the interface around the B&G model (SailSteer composite page, big-numeral data pages, wind and time plots, laylines) and design out the weaknesses B&G owners and reviewers report. Keep pygame, Signal K, the polar math, the chart tiles, logging and replay. Replace the shell, the widgets and every page layout.

## Assumptions to confirm

These four choices change the plan. I picked a default for each.

1. **Screen.** A landscape touchscreen at the helm or nav station, anywhere from 800x480 to 1920x1080, also usable with mouse and keyboard on a laptop. Portrait gets a working layout but is not the design target.
2. **Racing.** Start line and race timer are in scope as the last phase. Drop phase 7 if the boat only cruises.
3. **Fonts.** Bundling one open-licence font family in the repo is acceptable. B612 is the proposed family; it was designed for aircraft cockpit displays. Confirm the licence text when adding the files.
4. **Framework.** pygame stays. No move to a web UI or Qt.

## What is wrong today

Findings from reading the code. Line numbers come from that read and should be rechecked as each item is picked up.

- **No large numbers.** The app has two fonts, 20 px bold and 14 px monospace, created once in `main.py:417-425`. The Sailing > Polars panel stacks about 45 rows of 14 px text, roughly 1000 px tall, with no scrolling or clipping.
- **Clicks miss their buttons.** Three click handlers recompute layout separately from drawing and have drifted: `pages/polar.py:812-834` is about 70 px off, `pages/log.py:151` is 22 px off, and `pages/polar_builder.py:638-657` can add the wrong session. Route and Replay record rectangles at draw time and are correct.
- **Small targets.** Buttons are 18 to 24 px tall. Tab hit areas cover only the label text (`tabs.py:46-63`).
- **No touch model.** There is no swipe, long-press or touch event handling. Taps work because SDL converts them to mouse clicks.
- **One dark theme.** `theme.py` is flat RGB constants. There is no daylight or night palette.
- **Frozen values.** Only Diagnostics hides stale data. Every other page keeps showing the last value after the feed stops.
- **No damping.** Only COG and SOG can be filtered (`signalk/filters.py`). AWA, AWS, STW, TWA and performance % redraw raw every frame.
- **Duplicated math.** True wind is recomputed in at least nine places, four of them in `pages/polar.py` per frame. Set, drift and leeway are copied between `pages/heading.py:263-302` and `pages/diagnostics.py:385-435`.
- **Wasted space.** The sidebar takes 20% of the width (`NAV_WIDTH_RATIO`), and the replay bar is drawn over the bottom of page content.

## B&G weaknesses and the fix for each

"Found" means a source turned up in my search on 2026-12-09 (listed at the end). "Experience" means it comes from my general knowledge of these products and was not verified in that search.

| # | Weakness | Basis | PolarPrism fix |
|---|---|---|---|
| 1 | Touchscreens respond poorly to wet fingers | Found: Practical Sailor Zeus3 test, yacht.de | Targets at least 56 px at 800x480, scaling up. No action requires a gesture. Every action has a key. Touch lock button. |
| 2 | Laylines jump around when wind, speed and heading are under-damped | Found: PBO review | Laylines use damped TWD. A shaded wedge shows the minimum and maximum TWD over the last 5 minutes, so the uncertainty is visible. |
| 3 | True wind and performance numbers are wrong when boat speed is miscalibrated, and nothing on screen says so | Found: SailingPerformance, B&G X-35 manual, Sailmon guide | After each tack, compare mean TWD before and after. If they differ by more than a set threshold, show a calibration warning with the measured difference. |
| 4 | Laylines page needs an H5000 CPU; SailSteer is locked to B&G hardware | Found: Triton2 manual, Panbo reader comment | Not applicable. Every feature runs from any Signal K feed. |
| 5 | Triton2 is 320x240, so dense pages are hard to read at distance | Found (spec); readability is my inference | Type scales with the window. Numerals fill their tile. |
| 6 | Damping and page content are changed in nested menus | Experience | Long-press (or right-click, or Enter) on any tile opens its own picker: what to show, damping level, alarm limits. |
| 7 | SailSteer packs many pointers that differ mainly by colour | Experience | Every pointer carries a letter tag. Three clutter levels: Steer, Tactical, All. |
| 8 | Numeric tiles show no history | Experience | Each tile has an optional sparkline and a trend arrow from `state.trend_samples`. |
| 9 | Loading polars is awkward | Experience | Already better here: Polar Builder creates polars from logged sailing. Keep and restyle. |

## Target design

### Shell

```
+------+----------------------------------------------------------+
| SAIL | SK ok   GPS ok   14:32:07         DAY/DUSK/NIGHT   ALARM |
| NAV  +---------------------+--------------------+---------------+
| RACE | BSP             kts |                    | TWS       kts |
| PLOT | 6.84                |    heading-up      | 14.2          |
| MORE | tgt 7.10        96% |    rose: boat,     | ~~sparkline~~ |
|      +---------------------+    A and T wind,   +---------------+
|      | TWA             deg |    target marks,   | HDG        °T |
|      | 38 S                |    laylines, COG,  | 247           |
|      | tgt 36         (+2) |    waypoint, tide  | COG 251       |
|      +---------------------+--------------------+---------------+
|      | HOLD on starboard. VMC 5.9 kts.      Opposite tack 323°T |
+------+----------------------------------------------------------+
```

- **Left rail** of five icon-and-label buttons, about 9% of the width instead of 20%. Tapping the active button hides the rail for a full-screen instrument. PgUp and PgDn, or a horizontal swipe, change page.
- **Status bar** shows Signal K link, GPS fix, time, replay state, palette switch and the alarm indicator. Losing the link turns the bar red and raises an alarm.
- **Replay bar** gets its own reserved strip in the layout.
- **Sub-pages** use a segmented control with full-height hit areas.

### Pages

| Page | Contents | Replaces |
|---|---|---|
| **Sail** (home) | SailSteer-style rose with tiles around it, advice strip below | Sailing > Polars panel, Sailing > Wind dial |
| **Data grids** | 1, 2, 4 or 6 big-numeral tiles. Presets: Upwind, Downwind, Passage. User-editable. | Heading > Headings, most of the polar panel |
| **Nav** | Chart with follow-boat, laylines, track, large controls | Navigation > Chart |
| **Plot** | Wind plot (TWD with lift and header shading, TWS) and the four trend panels | Trends, Sailing > Wind |
| **Race** | Timer, line pings, distance to line, bias, time to burn | new |
| **More** | Polar analysis, Polar Builder, Route, Log, Replay, Diagnostics, Settings | same pages, restyled |

### Data tile

One widget carries most of the interface:

- Label and unit in small caps at the top. True or magnetic is always marked.
- Numeral sized to 55% of tile height, capped so the widest expected string fits.
- Optional second line: target and delta, or sparkline.
- Stale state: numeral becomes `---` and the label dims after 5 seconds without an update (configurable, separate from the Diagnostics timeout).
- Port and starboard values show `P` or `S` and never rely on sign or colour alone.

### Palettes

Day (black on white, for direct sun), Dusk (the current dark scheme, tuned for contrast) and Night (red and amber on black). Because Night removes hue differences, shape and letter tags carry meaning in all three.

## Work phases

Each phase is one branch and one pull request, matching the repo's existing `feat/` and `fix/` pattern. Sizes are relative: S, M, L.

### Phase 0: Bug fixes and test rig (S)

Fix defects that would corrupt later testing, each with a failing test first.

- `replay/engine.py:190`: replay never writes `state.last_update`, so stale handling would blank every tile during replay. Write it.
- `boatpolars/parser.py:374-383`: `lookup_recommended_sail` always reads TWS column 0 and maps TWA rows by index ratio. Look up by value.
- `pages/wind.py:48`: 270° is labelled "S". The page is replaced in phase 4, so fix it there if phase 4 follows soon.
- `theme.py:85-94`: distances and XTE use the `speed_kts` format in Diagnostics. Add a distance format.
- `chart/renderer.py:391`: position label hard-codes N and W. `chart/renderer.py:147`: boat icon rotates by magnetic heading while its lines are true.
- `pages/route.py:441`: GPX namespace is `topografix.net`; the schema is at `topografix.com`.
- `routes/parser.py:105-106`: `point_to_segment_bearing_and_distance` converts radians twice. Fix it and use it for route XTE.
- `pages/settings.py:850`: filter analysis blocks the UI thread. Run it in a worker.

Add launch flags to `main.py:388-404`: `--replay FILE`, `--size WxH`, and `--screenshots DIR` (render each page at several sizes to PNG, then exit). These make every later phase checkable without a boat.

### Phase 1: Foundation (L)

New `ui/` package. Nothing visible changes yet.

- **`ui/scale.py`**: one scale factor from window size, type sizes by role (numeral, value, label, caption), minimum target size.
- **`ui/fonts.py`**: load the bundled family, cache fonts by size, cache rendered text. About 115 `font.render` calls currently run every frame.
- **`ui/palette.py`**: a `Palette` object with Day, Dusk and Night instances and a `current()` accessor. `theme.py` stays until the last page is converted.
- **`ui/hit.py`**: a per-frame hit map. Widgets register `(rect, action, payload)` while drawing, and clicks resolve against the last drawn frame. This removes the whole class of click-offset bugs.
- **`ui/widgets.py`**: Button, Toggle, Stepper, Segmented, ListRow, Panel, DataTile, Sparkline, Dial. `pages/rose.py` becomes the base of Dial.
- **`ui/page.py`**: a `Page` protocol (`draw(ctx)`, `on_action`, `on_key`, optional `on_enter` and `on_exit`) and a registry that replaces the if/elif chain at `main.py:343-365`.
- **Input**: swipe and long-press detection built on mouse events, so touch and mouse share one path. A help overlay lists keys for the current page. Key conflicts such as `S` and `M` on Sailing sub-tabs get resolved here.
- **`signalk/derived.py`**: one `Derived` snapshot per frame with TWA, TWS, TWD, target speed, performance %, target TWA up and down, actual VMG, VMC, course TWA, opposite-tack heading, layline bearings, and set and drift solved as a vector (ground vector minus water vector). Seed it from `build_trend_sample` (`signalk/client.py:426`), which already computes most of these. Reuse `lookup_speed`, `calc_vmg`, `calc_vmc`, `compute_true_wind` from `boatpolars/parser.py` and `waypoint_bearing_rad` from `signalk/models.py:203`.
- **Damping**: extend `FilterManager` to AWA, AWS, STW, heading, TWA, TWS and TWD with levels 0 to 9. Replace the fixed `dt=1.0` at `signalk/models.py:328-334` with measured time. Display reads damped values; logs keep raw values.

Add `ui/` and `signalk/derived.py` to the mypy list in `.github/workflows/ci.yml`.

### Phase 2: Shell (M)

Rail, status bar, palette switch, reserved replay strip, page registry wired into `main.py`. Old pages run inside the new shell through a thin adapter, so the app stays usable after every phase. Persist palette, rail state and window mode in `state.json` via `save_state` (`config.py:365-447`). Add `[display]` options: `palette`, `font_scale`, `units`, `fullscreen`.

### Phase 3: Sail page and data grids (L)

The main payoff. Build the rose with all pointers from `Derived`, the corner tiles, the advice strip (reusing `_compute_polar_recommendation`, `pages/polar.py:108`, and its 5 second hold), clutter levels, and the tile picker. Data grid presets and the page editor come with it. Page definitions live in a new `[pages]` config section.

`tests/test_polar_wind.py` asserts pixel colours on the old rose and will need rewriting against the new Dial.

### Phase 4: Plot and Nav (M)

- **Wind plot**: TWD around its rolling mean with unwrap, which fixes the 0/360 jump in the current Direction panel. Shade lifts and headers for the current tack. TWS strip below.
- **Trends**: keep the four panels, add units, enlarge legends, tap a panel to maximise it.
- **Chart**: follow-boat and recentre button, heading-up option, track line from `trend_samples` positions (position must be added to the sample), laylines to the active waypoint with the shift wedge, a short COG predictor instead of full-length lines, 56 px controls.
- **Routes**: arrival radius with automatic leg advance, ETA computed in `Derived` so it no longer depends on which page drew last.

### Phase 5: Remaining pages (M)

Restyle Polar analysis, Polar Builder, Route, Log, Replay, Diagnostics and Settings with the shared widgets. The polar panel's controls (polar, TWS band, sails, logging) move to a drawer. Destructive actions such as deleting a builder group get a confirm step. Settings gains palette, units, font scale, damping levels and the page editor. Update `manual.md` and add screenshots to `README.md` from the `--screenshots` output.

### Phase 6: Alarms and safety (M)

- Add depth (`environment.depth.belowTransducer`) to `PATH_MAP` (`signalk/models.py:31-62`) and to the log format.
- Alarm framework with a banner in the status bar, optional sound, and acknowledge. Alarms: shallow depth, link lost, stale GPS, off course, wind shift beyond a limit, and the calibration warning from row 3 of the table above.
- MOB button: marks the position and switches to a bearing-and-distance-back page.

### Phase 7: Race (M, optional)

Countdown timer with sync, ping each end of the line, distance to line, line bias against TWD, time to burn from polar target speed. The MARK POSITION code at `pages/route.py:358` is the model for pings; `haversine_distance_m` and `initial_bearing_rad` in `routes/parser.py` supply the geometry. Tack and gybe detection from signed TWA history feeds both this page and the calibration check.

## Verification

Per phase:

1. `ruff check .`, `ruff format --check .`, mypy and `pytest tests/ -v` with `SDL_VIDEODRIVER=dummy`, as CI does.
2. Layout tests on the hit map at 800x480, 1280x800, 1920x1080 and 480x800: every target meets the minimum size, no two targets overlap, no text exceeds its tile.
3. Unit tests for `Derived` against hand-worked cases, including the vector set and drift and the layline bearings.
4. `python main.py --replay sailing_logs/sailing_20260605_214000.jsonl --screenshots out/` and a visual review of the PNGs in all three palettes.
5. A live run against the Signal K server, checked from the helm position in daylight and at night, with wet hands for the touch targets.

Pixel-exact golden images are left out on purpose, because font rasterisation differs between Windows and the Linux CI runner.

## Sources for the B&G findings

- Practical Sailor, "Testing the B&G Zeus3 Nav System": https://www.practical-sailor.com/marine-electronics/testing-the-bg-zeus3-nav-system/
- yacht.de, "Seaworthy: chartplotter even without a touchscreen": https://www.yacht.de/en/equipment/electronics/navigation-seaworthy-chartplotter-even-without-a-touchscreen/
- PBO review citing damping to calm laylines: https://pbo.co.uk/?p=21854
- SailingPerformance on boat-speed error and asymmetric true wind: https://www.sail-world.com/news/286139/Introducing-the-Calibrator-from-SailingPerformance
- B&G X-35 installation and operation manual: https://manuals.online/bandg/boat/x-35/installation-and-operation-manual/1xs47
- Sailmon Calibration Manual V3.0: https://sailmon.com/wp-content/uploads/2023/06/Sailmon-Calibration-Manual-and-Data-Reference-V3.0.pdf
- B&G Triton2 manual, Laylines page requirement: https://www.manualslib.com/manual/1224005/BAndg-Triton2.html?page=20
- Panbo, Navico writers event 2014: https://panbo.com/archives/2014/02/navico_writers_event_2014_bg_simrad_lowrance_product_highlights.html
- Practical Sailor, "Wind Systems Part 2: Data Display and User Interface": https://www.practical-sailor.com/marine-electronics/wind-systems-part-2-data-display-and-user-interface
