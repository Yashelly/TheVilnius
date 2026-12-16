# Game shell: bringing the game experience up for an area

This procedure grows with each milestone of the game experience plan. It says what to configure,
which commands to run, what to look at, and which checks are automatic. The engine (`game/src`) holds no
city names, coordinates or distances tuned for one place: everything city-specific arrives through the scene
manifest, which the harness writes from the data and the configuration.

Sections so far: 1. Opening view and camera (M1). 2. Base layer and sky (M2, first slice). 3. Phones and device
profiles. 4. Looking around: the interface for exploring (places, time of day, share, names; direction A "Bare").

## 1. Opening view and camera (M1)

### What the game does

- `./city preview` with no argument opens the city's tiled scene (`generated/<city>-tiles`, else `pilot`) in
  3D, full-screen, at the scene's **home view**, at the city's **time now** (live). A street atlas argument
  (`./city preview vilnius`) opens its `-tiles` scene in the game and prints the atlas URL for Survey mode.
- **Survey mode** is the research viewer as it was: sidebar, preset strip, instant preset cameras, the fixed
  fog band of road, water and stop views, and the old camera limits. Open it with `?survey=1` or the
  `` ` `` key. Every flag that drives a capture, study or benchmark
  (`view`, `blind`, `stop`, `street=1`, `shots`, `bench`) implies it, so their output is unchanged;
  `?survey=0` forces the game view. The 2D atlas is always Survey mode.
- The camera (`game/src/camera-rig.js`): left-drag grabs the ground (right-drag too); the wheel and trackpad
  pinch zoom toward the cursor; two-finger trackpad scroll moves; middle-drag or Alt+drag rotates (horizontal)
  and tilts (vertical); WASD or arrows move at a speed that scales with height; Q / E rotate; R / F tilt;
  + / − zoom; N turns north up; Home or a double-click on the compass returns home; a click on the compass
  turns north up; a double-click flies to the point. `?scroll=zoom` or `?scroll=move` overrides the guess
  between a mouse wheel and a trackpad (the future settings switch).
- Feel: the ground point under the cursor stays under it while dragging and zooming; damped moves settle
  in about 0.2 s; a released drag glides for about 0.35 s; zoom steps are exponential; tilt follows zoom
  (about 74° from vertical at eye level, 66° at 40 m, 57° at 300 m, 38° at 2.5 km, top-down at the strategic
  distance) until a manual tilt, which holds until the next zoom by a factor of two. Programmatic moves are
  0.6–1.5 s eased flights that rise over long hops. The target stays inside the bounds (soft edge with
  friction, springs back).
- Collision keeps the viewing angle. Rising terrain lifts camera and target together. A building in the way
  of a drag, glide, key move, scroll, rotation, tilt or zoom stops that move at 1.6 m from its walls and roof
  (a drag slides along the wall when one axis is free); the camera is never lifted alone, which used to tip
  the view onto the roofs (M1 review). A flight landing in a building, or a building streaming in around a
  still camera, lifts the whole rig above it.
- Haze: fog near and far are 6 and 30 times the camera distance to the ground under the screen centre
  (at least 350 m and 2.2 km), divided by a strength that fades to zero toward top-down and in the strategic
  view, so zooming out never greys the city. Tiles load within 32 camera distances (at least 2.7 km) of the
  eye; the radius no longer comes from the fog. Survey views without fog still load every tile in the frustum.
- Three control goals ("Drag to move", "Scroll to zoom", "Click a building or a bus", or "Click a building"
  without scheduled transit) replace the help line. The third accepts any selection, because vehicles are a
  few pixels from the opening view. Each completes itself on the first matching input and is not shown again
  (local storage key `control-goals-v1`; remove it to see them again).
- A click in the game view outlines the object and shows its name in a one-line label next to it
  (`selection-label.js`), a stand-in for the selection card of M4. Esc or a click on empty ground clears it.

### The experience block

The harness writes `experience` (version 1) into every version 3 manifest (`./city export-tiles`,
`./city build --tiles`) and every version 1 scene (`./city build`). A scene without one still opens: the game
derives the same home view and bounds itself (`game/src/experience.js`).

| Field | Default derived from the data | Override in the configuration |
|---|---|---|
| `home` (lon, lat, distance_m, heading_deg, tilt_deg) | First landmark inside the scene bbox, looking the way its curated camera looks (eye → look_at); else the bbox centre looking north. Distance 20 % of the larger bbox side, 250–1500 m; tilt 55° from vertical. | `"home": {"landmark": "<id>"}` or `{"lon", "lat"}`, plus any of `distance_m`, `heading_deg`, `tilt_deg` |
| `bounds.bbox` | The scene bbox (for a merged city bundle, the city configuration's bbox) | `"bounds": [w, s, e, n]` |
| `zoom.min_distance_m` | 6 m (eye level) | `"zoom": {"min_distance_m", "max_distance_m", "strategic_distance_m"}` |
| maximum distance | Not stored: the game fits the whole bounds in view from above for the window's aspect | `zoom.max_distance_m` |
| `default_hour` | The afternoon time when the sun stands at 70 % of that day's maximum elevation on the scene clock's date and place (decided 2026-12-05, UX-PLAN 4.4), at the 5-minute step at or before the crossing; the time of the highest sun when it never rises. The source note records both angles, e.g. 9.2° of 13.2° on 4 December in Vilnius (14:05) | `"default_hour": "HH:MM"` |

Overrides live under `"experience"` in the configuration: the city configuration for a merged city bundle
(`configs/vilnius.json` opens over the Cathedral), the area configuration otherwise. Each value records in
`origin` and `source` whether it was derived or configured, and how. **`default_hour` is no longer where the game
starts (changed 2026-12-10):** the game opens at the city's own local time now, in the scene's time zone and not
the viewer's, with the clock live; `default_hour` stays in the block only as the fallback for a scene whose clock has
no time zone (where "now" cannot be told in the city's time) and for tools that want a good-looking hour. A `time=`
in the URL still wins. Survey mode keeps the present time, as before.

### Steps for a new area

1. Build the area as usual, with tiles: `./city build <area> --tiles` (or `./city export-tiles <area> --out
   generated/<area>-tiles` for an existing build). The block is derived on the way; warnings are printed.
2. For an existing bundle, or after changing the overrides: `./city experience <area>-tiles` rewrites the
   block in place, and `./city experience <area>-tiles --check` validates it and says which fields differ
   from a fresh derivation. On a version 1 scene the command only checks, because the scene hash is
   recorded in `sources.json`; rebuild to embed.
3. Open it: `./city preview <area>-tiles --port <free port>`. The first frame should show the home view in 3D
   with something recognizable in the middle, at the city's time now.
4. Look at it from the normal gameplay camera: drag, zoom from eye level to the whole bounds and back, press
   Home. No fog wall at any height, no blank screen at the edge of the bounds, the camera never goes under
   the ground or through a roof.
5. If the derived home view is wrong (a minor landmark, a poor direction), set `"experience": {"home":
   {"landmark": "<id>"}}` in the configuration and repeat step 2. Do not change engine code.
6. Run the automatic checks below and record the results with the milestone report.

### Checks

Automatic:

- `./city experience <area>-tiles --check`: the block is valid (version, bounds inside WGS84 and overlapping
  the scene, home inside the bounds and over a built tile, distance inside the zoom range, hour `HH:MM`).
- `node game/scripts/check-camera.mjs --url "<preview URL>" [--shots <dir>] [--out result.json]`: scripted
  input against a running preview. Mouse drag and right-drag keep the grabbed ground point within 2 px of
  the cursor at every step; wheel zoom in and out and trackpad pinch keep the cursor point within 2 px in
  every frame of the settle; each two-finger scroll event moves the point under the cursor by its delta;
  flights, double-click and Home end on their target; WASD, Q and R move, rotate and tilt; at eye level next
  to a building, two drags toward its facade and one back keep the tilt within 3° and the camera 1.5 m clear
  of every surface; eye level is reachable above terrain and roofs; zooming out to the whole bounds never puts the haze closer than four
  camera distances.
- `./city camera-path <area>-tiles --out <dir> [--path stops.json]`: flies the game camera along a path
  (default: home, the whole bounds from above, home again, eye level at home) and saves a screenshot and the
  camera pose, haze range and load radius of every stop in `<dir>/<area>/path.json`. Keep the images for the
  milestone report and compare later runs by eye; they are not pixel-stable while vehicles move.
- `./city shots <area> --out <dir>` and `./city shots-compare <ref> <new>`: the existing `?view=` captures,
  which run in Survey mode and must stay unchanged within tolerance.
- `node --test game/tests` and `.venv/bin/python -m unittest discover -s tests`: unit tests, including the
  camera helpers (`camera-math.test.js`), the experience block (`experience.test.js`,
  `tests/test_experience.py`) and the control goals.

- `node game/scripts/check-roofs.mjs --url "<preview URL>" --headed [--loads 10] [--time 14:05] [--out result.json]`: loads the
  game view in a new browser with a fresh profile each time (cold shader and texture caches), and at the home
  view samples the pixels where camera rays hit upward-facing building faces; a load fails when more than 5 %
  of them are near-black. Run it headed on a real GPU: black roofs (a texture-array race, M2a fixes report)
  never showed in headless Chrome. `window.__viewer.camera.fabricState()` reports the fabric arrays (layers,
  painted, capacity, CPU and GPU versions) for diagnosis.
- `window.__viewer.camera.loadSteps()` lists the loading steps with their times. In the game view the status
  names the current step and goes once the near tiles and the base layer are drawn and the camera responds
  ("Playable", also the performance mark `playable`; definitions in `game/src/perf.js`). Farther HLOD parents
  fade in over the base layer as they arrive. The timetable, advertising, tree impostors and admitted tile
  work finish in the background. At the device's memory ceiling, tiles left to the base layer do not delay
  `window.__sceneReady`.

Needs a person:

- A pass with a mouse and with a MacBook trackpad (pinch, two-finger scroll, Alt+drag) on the default area and
  one other area. Note anything that feels slow, floaty or surprising.
- Whether the home view is the place a player should see first. The derived default is only a start.

## 2. Base layer and sky (M2, first slice)

### What the game does

- The **base layer (L0)** covers the camera bounds plus 1.5 km with ground, water, forests, parks and grass,
  farmland and built-up land use, every road by class, railways, rivers and district names. It is loaded once
  at start, decoded and painted in a worker. The worker transfers the painted pixel bytes for WebGL upload.
  The base is drawn under and beyond the detailed tiles at every zoom, so a drag never reaches blank ground. Before the detailed tiles finish, the base is drawn on its own: the first
  recognizable frame no longer waits for them (the loading note moves to the bottom edge meanwhile).
- The city configuration can also provide a background-building window. The Vilnius window uses simplified
  OpenStreetMap building rings with open courtyards, flat roofs, and mapped heights or levels where present.
  Common heights are estimated where the extract has no height. School footprints and fuel forecourts with
  their own base model take priority. The worker triangulates the geometry once. The same displayed tile
  coverage hides background buildings in detailed areas, using the full coverage up to its edges. The
  building and assumption switches also apply to these simplified forms.
- At close range the base worker repaints the camera neighbourhood from the bundled OSM vectors and any
  configured [ground imagery](GROUND-IMAGERY.md). It decodes only the image tiles intersecting that window and
  keeps one local texture up to 1536 × 1536 pixels. The window spans 768 m at street level and 2048 m higher up.
  Its edges blend into the city overview. Browsers without worker canvas support use the overview.
  A detailed parcel takes priority wherever its actual surface was mapped.
- The base stays visible until a detailed tile has arrived. Around the outside of detailed coverage, the tile
  surface meets the base through an 80 m transition. Ground queries use the same height blend. The overview
  fades into haze over the final 1.2 km of the base rectangle.
- District names appear above 1.4 km of camera distance. Where they would overlap, larger districts win, then
  the one nearer the screen centre; each keeps 10 px from the others.
- A **sky dome** replaces the flat background in the game view: the horizon is the haze colour that the clock
  sets from the sun model, the zenith and a glow around the sun come from the same model (`sun.js`
  `skyState`), so distant ground melts into the sky at every hour. Survey mode keeps the flat background and
  has no base layer, so its captures are unchanged.
- Ground grab, collision and flights use the base heights outside the tiles.
- **Start in time.** Every moment of a start agrees with the city clock; nothing is drawn at a fixed noon.
  1. Before any module or the scene file has loaded, a small script inlined as the first element of `<body>`
     (`src/start-page.js`, bundled by `vite.config.js` from the same clock and sky code, no request of its own)
     lays the page out as the game view and paints the page and the map with the sky colour of the starting
     instant.
  2. Once the scene file is read, `city-clock.js` `startLight` gives the light of the clock's first paint. The
     early base frame, the viewer before the clock starts and the base layer's night uniforms all take it.
  3. The clock (`startClock`) then starts from the same instant.

  The instant (`start-time.js` `startInstant`, the rule of branch `ux-explore` b23760f) is taken from the first of
  these that is available: `?time=`, the instant saved in this tab's session, or the city's own time now with the
  clock live. The scene's opening hour is used only for a clock without a time zone. The city's time now is the
  present instant read in the city's time zone, not the viewer's. Before the scene file the page reads it in the
  bundled daylight profile's zone, so the page, the early frame and the clock show the same hour from the first paint.
  Review aid: `?holdViewer=<ms>` keeps the early base frames on screen that long, as on a phone
  whose tile workers are slower than the base file. Evidence:
  night-look report, Start in time.

### The base file

`./city base <area>` writes `base-<hash>.json` into `generated/<area>-tiles` and references it from the manifest
as `base` (file, size, counts, rectangle and build date). A re-export of the tiles keeps the reference; run the
command again after a re-export that changed the terrain. Contents (version 1, city metric frame of the bundle:
x east, z south, whole metres from the manifest origin, delta-encoded):

| Field | Source | Status |
|---|---|---|
| `terrain` (100 m grid aligned with the tile grid, decimetres above the scene datum, rows delta-encoded) | Mapzen Skadi tile(s) from the cache, shifted by the median tile-minus-Skadi difference; nodes near detailed coverage edges and exposed tile boundaries match the tile, other interior nodes are kept below nearby tile ground, and the correction blends out over 300 m | derived |
| `water`, `green`, `landuse` (polygons with holes, by class) | OpenStreetMap extract of the city inventory | observed |
| `rivers`, `roads`, `rails` (lines by class) | same | observed geometry and class; ribbon widths per class `road_width_m`, `river_width_m` are estimated |
| `districts` (name, label point, area) | the inventory's district boundaries | observed names, derived points |
| `backdrop_buildings` (optional height in metres and encoded footprint rings) | OpenStreetMap extract inside the configured WGS84 window | observed footprints, simplified contours and estimated heights |
| `tile_ground` | the bundle's tiles (terrain extent within each tile square) | derived |
| `coverage`, `attributes`, `sources`, `receipts` | counts and kilometres per class, terrain agreement, OSM snapshot date, cache receipts | provenance |

The build date lives in the manifest, not in the hashed file, so a cached rebuild writes the same file.
Measured on 2026-12-05: Vilnius 33.4 × 34.2 km, 5.9 MB, 2.14 MB gzip (with the fuel-station forecourts another
change adds to the file), 1:18 cold and 0:39 warm; West 3.8 × 4.6 km, 0.24 MB, 0.1 MB gzip, 0:31.

### Steps for a new area

1. Build or export the area's tiled scene first (section 1, steps 1–2), then run
   `./city base <area> --offline`. The city configuration named by `--city` (default `vilnius`) supplies the
   inventory sources; the Skadi tile comes from the cache of an earlier terrain build. A Skadi tile missing
   from the cache is reported in `coverage.terrain.tiles`, and its nodes take the nearest available height
   (`extrapolated_nodes`).
2. Read the printed report: compressed size (target under 3 MB), feature counts per class, `offset_m` and
   `median_abs_difference_m` (how far the coarse terrain is from the tiles' terrain; a few metres is normal,
   tens of metres mean a datum problem), and the districts found.
3. Open the game and drag to the bounds in every direction; zoom out to the whole bounds. Look at the tile
   edges from street level and from above: no gaps, steps or flicker where the base meets a tile.
4. Run `node game/scripts/check-base.mjs --url "<preview URL>"`.

### Checks

Automatic:

- `node game/scripts/check-base.mjs --url "<preview URL>" [--shots <dir>] [--out result.json]`: time from
  navigation to the first base frame and to the full viewer (the base frame must come first), then real
  mouse drags from the home view in eight directions until the target stops at the bounds; after every few
  drags, under 2 % of the lower 60 % of the canvas may have the bare background colour.
- `tests/test_base_layer.py` and `game/tests/base-layer.test.js`: classification of OSM tags, encoding and
  decoding, the terrain conformance and the painter.
- `deploy/pack_scene.py` packs the base file with the tiles.

Needs a person:

- The look of the base from the normal gameplay camera: whether roads, water and green read as the same city
  as the tiles, and whether any tile edge shows a step.

## 3. Phones and device profiles

### What the game does

- The game view picks a **device profile** at start (`game/src/device-profile.js`, the only place its values live).
  `high` is the desktop profile and keeps every value the viewer had before profiles. `low` is chosen when any of
  these holds: the primary pointer is coarse and cannot hover (a touch-first phone or tablet), the screen's short
  side is under 600 CSS px, `navigator.deviceMemory` reports 4 GB or less, or `MAX_TEXTURE_SIZE` is under 8192.
  `minimal` is chosen instead of `low` when the previous load in the same tab ended without the page being hidden
  or left, which is what a memory kill looks like (a marker in session storage). Survey mode is always `high`.
- `?profile=high|low|minimal` overrides the choice. `window.__deviceProfile` holds the profile, its reasons and the
  signals read.
- The detailed tiles stop starting new loads at the profile's ceiling (nearest first, so the far ones are left to
  the base layer). A drawn tile is never evicted, a stand-in for an unbuilt wanted node included (evicting it
  flashed a hole that was filled again a moment later); the bytes of drawn stand-ins do not count against the
  ceiling, up to the gap between ceiling and budget, so the tiles that replace them can start. A
  A wanted tile that the ceiling holds back outranks a hidden tile kept for its grace period: hidden tiles unwanted
  for more than 1.5 s go first, oldest first, until it can start, so coming back to a place does not wait for the
  tiles of the place just left. Automatic detail limits and recovery after a memory kill run silently.
  The base layer and tiles already shown stay on screen. A lost WebGL context still offers a Reload button.
- A built tile that is neither wanted nor drawn is released after the profile's idle time (phones), and on every
  profile one grace period after it stops being wanted if it was never drawn. The provisional camera of the opening view does not
  count as drawing: the coarse tiles that only it selects (its pose differs from the real home camera by the ground
  height, unknown before the tiles arrive) are released soon after the real camera takes over.
- The ceiling counts a tile being fetched or built at the mean cost of a built tile, and a tile starts while the
  load is below the ceiling. A stricter mode (`tileCeilingMode: 'own'`: each tile at its own predicted cost, one
  heavy build at a time, a start allowance and a minimum display time) kept the phone further from its limit but made
  walks visibly heavier on the iPhone, so it is off; `?ceilingMode=own`, `?heavyBuilds=`, `?heavyMb=`,
  `?startAllowanceMb=` and `?minShow=` turn its parts on for tuning (docs/evidence/ux-mobile/REPORT.md 13–15).
- A drawn stand-in gives way only when every wanted tile under it is ready. When the ceiling holds one of those
  tiles, it may start anyway, one at a time, while the tiles left once the stand-ins go stay within the gap between
  ceiling and budget over the ceiling. Without this the last tile waited for room the stand-ins held, and the view
  stayed coarse until the camera moved (11–39 s, REPORT.md 22–23). `?standInRelease=0` turns it off to compare.
- The opening tiles are chosen at the height the game camera draws at (`drawingHeight`: CSS height × the capped
  pixel ratio), not innerHeight × devicePixelRatio. A 3× phone otherwise chose twice the detail, and every load built
  about 100 MB of leaves and then the same ground again as parents (REPORT.md 26).
- While nothing is built, tiles in flight count at their own predicted cost (`?firstWave=0` to compare), and an
  HLOD parent starts only if it fits at its own predicted cost (`?ownCostParents=0`). Leaves keep the mean-cost rule.
- Phones replace a tile worker as soon as it returns a runtime parent, so the merge's garbage goes with it
  (`?recycle=0` to compare). A tile that failed is tried once more after 3 s. After the first shader compile
  timeout no later tile waits for programs to report linked (Safari after a GPU process restart never does).
- `?perf=1` shows this load's ceiling holds, failed and retried tiles, and whether shader waits were given up.
- Phones keep their last 40 tile events (start, built, unload, held, each with the ceiling's figures) in
  sessionStorage beside the crash marker (`flight-recorder.js`). On the load after a kill, `?perf=1` shows them in a
  panel at the top: which tiles were building and how full the ceiling was. The desktop profile records nothing.
- Parent tiles are merged from leaf files at runtime, and one merge holds every input leaf and its output at once.
  Phones build no parent coarser than L2 and only one parent at a time, so these merges never stack up into a memory
  spike; coarser views fall back to the base layer.
- Touch: one finger drags the ground, two fingers pinch to zoom, twist to turn and move together vertically to
  tilt. In the game view the page never scales or scrolls itself (`touch-action: none`, `overscroll-behavior`,
  Safari gesture events cancelled), and touch-first devices get finger wording in the control goals.

| Value | `high` (desktop) | `low` | `minimal` |
|---|---|---|---|
| Pixel ratio cap | 2 | 1.5 | 1 |
| Load radius, d = camera distance | max(2.7 km, 32 d) | clamp(3 d, 1.2–4 km) | clamp(2 d, 0.8–2.5 km) |
| Haze | near max(350 m, 6 d), far max(2.2 km, 30 d) | the same, but near ≤ 0.35 and far ≤ 1.05 × load radius | as `low` |
| Tile budget (evict unwanted above) | 1 GB | 220 MB | 140 MB |
| Tile ceiling (start nothing above) | none | 320 MB | 200 MB |
| Release a tile neither wanted nor drawn after | never (budget or distance) | 120 s | 60 s |
| Grace: a tile wanted this recently is not evicted for the budget | 3 s | 10 s | 8 s |
| Unwanted tiles beyond this × load radius go at once | 1.3 | 2 | 1.6 |
| Coarsest parent level built (coarser nodes left to the base layer) | any | L2 | L2 |
| Parent tiles built at once | any | 1 | 1 |
| Replace a tile worker after each runtime parent | no | yes | yes |
| How the ceiling counts tiles in flight (`tileCeilingMode`) | (no ceiling) | mean cost | mean cost |
| Base ground texture | 4096² | 2048² | 2048² |
| Tile workers | min(4, cores − 1) | 2 | 1 |
| Full tree detail up to | 70 m | 45 m | 30 m |
| Vehicles drawn from | any size | 4 px long | 8 px long |
| Height-mode colours and fabric colour copy on the CPU | kept | dropped (Survey only) | dropped |
| Road traffic, scheduled transit | on | on | off |

Measurements and the reasons for each value: `docs/evidence/ux-mobile/REPORT.md`.

### Checks

Automatic:

- `node game/scripts/check-mobile.mjs --url "<preview URL>" [--profile low|high|minimal] [--seconds 90] [--touch 120]
  [--out result.json] [--shots dir]`: opens the game in a 393 × 852 phone page (DPR 3, touch) and samples the JS heap,
  a GPU memory estimate from the scene graph (geometry, textures, shadow maps), the renderer's texture and geometry
  counts, tiles, load radius and notices; with `--touch` it then drags, pinches and twists with touch events and
  checks that the page did not scroll or scale. `--mobile false --width 1440 --height 900 --dpr 2` measures the
  desktop page for an A/B against an earlier build. Chrome stands in for the phone here: it measures what the page
  asks for, not what Safari allows.
- `node --test game/tests/device-profile.test.js`: the desktop values are unchanged, signals choose the profile, the
  override and the crash marker work, touch wording.
- The desktop checks of sections 1 and 2 (`check-camera.mjs`, `check-base.mjs`, `check-roofs.mjs --headed`) and an
  A/B of `?perf=1` numbers at the home view must show no change.

Needs a person:

- A real phone. The iOS Simulator runs Safari's code but does not enforce the per-tab memory limit, so it shows
  script errors and the tab's footprint (`footprint -p <WebContent pid>` on the Mac) but cannot show a kill. On the
  phone: five cold loads in a row (close the tab each time) reach the home view and survive two minutes of dragging,
  pinching and twisting. If a tab dies, read the JetsamEvent report (Settings › Privacy & Security › Analytics &
  Improvements › Analytics Data) and connect the phone to Safari's Web Inspector (Develop menu) for the Timelines.


## 4. Looking around: places, time of day, share and names

For now the game is a beautiful interactive city to look around in. This section is the interface for that: no
money, goals, speed or build controls. Its visual language is **direction A, "Bare"** (chosen 2026-12-09, see
`docs/evidence/ux-explore/REPORT.md`): no panels, no boxes, no borders. Type and thin line icons are drawn straight
on the city; they stay legible through a tight shadow that hugs their own strokes (a hairline dark edge and two
close glows per glyph, a stack of drop-shadows per icon), never through a patch, pool or vignette behind them (round 5: no
element of the interface paints a gradient or a dark block; `check-hud.mjs` looks for them in every pseudo-element). Colour is the city's: the sodium amber of the street lamps (`#e9c88a`) for the sun, the caret and
what is active. The type is Barlow Semi Condensed (SIL OFL, `game/src/hud/fonts/OFL-Barlow.txt`), self-hosted,
about 75 KB for the two weights in both Latin ranges. Everything is CSS variables in `game/src/hud/tokens.css`;
`hud.css` reads nothing else, so the final tokens of the visual-language session (`docs/UI-STYLE.md`) replace that
one file.

### What the game does

- **Places** (`hud/places.js`, `hud/place-search.js`). A search icon at the top left (`/` or Ctrl/Cmd+K) opens into
  one line. Before anything is typed it lists the experience block's featured landmarks and districts as lines of
  type under two small headings; typing searches every landmark of the scene, the experience places and the named
  monument, school, fountain, waterway and street views, ignoring case and diacritics ("uzupis" finds "Užupis"),
  and then each line says its kind on the name's own line (under a heading it would repeat it). Every row has the same
  padding and a single-line row one height; a long name wraps inside its own row at the same size, never cut; the list is
  limited so that it cannot reach the time line. `street_views` is a list of frontage studies, not of streets, so a view
  there says what it is with its own `kind` (`street`, `place`, `study`, ...); without one an id ending `-street` or `-avenue`
  is a street, advertising captures (`-ad-`, `-banner`, `-billboard`, `-panel`) are studies that stay in Survey mode, and
  anything else is a `place` ("Gediminas Hill and Upper Castle" is a Place). A name is never read to find the kind. Arrows move, Escape closes. **Enter** flies to the
  highlighted line (the first for a typed query) whether it arrives as a key press, as a key event that carries only
  keyCode 13, or as the form's own submit (a phone's "Go" key; without a handler the browser reloaded the page).
  A choice flies the rig to a three-quarter view of the place. Place names use the manifest alone.
- **Addresses** (`hud/address-search.js`). The first numbered search downloads the scene's optional local
  index once. Search by street and house number, with an optional locality, and select a row to mark the registered
  point. The marker clears on the next map gesture. See the build and checks.
- **Following transit** (`hud/ride.js`). A near miss over the road can select a bus or trolleybus. Direct hits
  on buildings, vehicles and stops take priority. Follow tracks the selected trip through changes of detail.
  Stop following, manual camera input, Escape, another selection or loss of the trip releases the camera.
- **Time of day** (`hud/time-control.js`, `hud/time-driver.js`, `hud/day-model.js`). Closed it is a thin line along
  the bottom edge painted with the sky colour of the sun model (the same `skyState` the clock lights the city with),
  an amber sun at the hour and the hour with the light's name above it, in one row. A tap on the line or the hour
  opens an arc across the upper part of the view: the sun, or the moon at night, slides along it; Dawn, Noon, Dusk
  and Night glide to their moments (from the day's own sun). The marks stand above the line, each clear of the sun
  wherever the sun is under it, of the line, of the other marks and of the corner icons: a small solver places them from
  their measured size (sideways, then up a row), with a dot on the line at each moment; on a phone the share and names
  icons step aside while the arc is open. The readout under the sun never crosses the line or leaves the screen. No
  veil is drawn over the city: the line carries a dark hairline of its own. **Now** returns to the live time in the city and lets
  the clock run live again. The game starts live: the closed label reads **Now · 21:30** (with Now in the accent) while
  the view is live and a plain **21:30** once an hour has been chosen; the open arc says "Now · Night" the same way.
  Dragging the sun, a key or a mark leaves live mode. The arc leaves with Escape, a click elsewhere, the search, or the next camera move.
  The sun follows the finger at once; the city follows through a driver that eases toward the target, applies at
  most one clock step per frame, and spaces steps by what the frames after a step cost. Keyboard on the sun: arrows
  5 min, Shift or Page keys 1 h, Home and End dawn and dusk. Setting the hour pauses the clock, as `clock.seek`
  always did; Now restarts it on the city's time.
- **Share** (`hud/share.js`, `hud/hud.js`). The address bar always holds the view, and the hour when one is chosen: `cam=lon,lat,
  distance_m,heading_deg,tilt_deg` and, **only when the hour is a chosen one**, `time=HH:MM`, written 450 ms after the
  camera or clock stops changing. A link made while the city is live carries no hour and opens live. A page opened
  on the link opens there, at that hour if it has one; the first Home returns to the scene's home view. The share
  icon copies the address (the share sheet on touch devices).
- **Names** (`hud/labels.js`, `hud/landmark-anchor.js`). **Off by default** (round 4): the map shows no street or
  landmark names until something is clicked (see Selecting) or the **Names** icon (a bare "A" with a baseline, under the
  share icon, key `N`) is turned on. The district names of the far view stay the base layer's. The choice is kept for
  the visit (session storage `hud-names`) and travels in the share link as `names=1` while it is on. With the names off
  the interface builds no street or landmark anchors at all; the first time they are turned on they are made from the
  tiles that are loaded, and from then on for each tile that arrives. Landmark names (with an amber dot) and street
  names (small capitals, turned along the street) appear by camera distance: streets under 1.3 km, landmarks under 5.5 km, only
  the featured landmarks above 800 m, nothing above that; district names stay the base layer's (above 1.4 km) in
  the same type. A fixed pool of 30 elements is reassigned to the labels that win a greedy decluttering. A street
  is named once on the screen unless it runs more than about half the screen's long side. A landmark's name is
  anchored on its own building: the footprint that holds the point its curated camera looks at (else the nearest
  within 20 m), at the roof centre, at the height of the tallest part; a landmark that is no building keeps an
  estimate. Positions change only on frames that render with a moved camera, as `transform` alone.
  Street names follow the city's `street_names` rule (below).
- **Selecting** (`hud/selectable.js`, `hud/selection-name.js`, `main.js`). A click selects only what has a name or a
  meaningful kind: buildings (education buildings and fuel stations among them), streets that have a name, bridges, stops,
  transit vehicles, monuments, fountains and named water. Ground, grass, unnamed water, street surface without a street
  name, lamps, trees, signs, signals, crossings, advertising, cars and walkers are **empty space**: the ray goes through
  them (lamps and trees are not even tested), the ground ends the search, and a click on empty space dismisses the
  selection. The word "Object" never reaches the screen: a thing without a name shows its kind and, where the data has
  it, its address on the line under it ("Apartment building", then "Tilto g. 7"); a named thing shows the name, beneath it
  in small capitals its kind, and for a building its address under that. A street says only its name: "Road" under it adds
  nothing; kinds stay where they inform (stop, monument, kind of building, bridge, water). A name the data builders made up ("Fountain candidate way 3197…") is not a name. The name is drawn on the map in the
  interface's type, with the glyphs' own shadow and no patch or box: a building's above its roof (the footprint's
  centre at the tallest part) on a thin leader; a street's along the street at the clicked point, turned to stay
  upright; a stop's, a monument's, a fountain's and the water's on a leader from the clicked point; a vehicle's follows
  the vehicle. It stands under its thing when the top of the screen is too near and never leaves the screen sideways.
  The highlight is lamp amber: a selected building glows itself (`hud/selection-glow.js`: its own triangles in a warm
  tint strongest on the roof and fading down the walls, plus a thin rim along its edges; the same by day and by night, two
  draw calls while it is selected and none otherwise; landmarks keep their tint), the whole street (every piece of the
  same name within 450 m) as one line batch; a ring where the leader touches. A stop is marked on its own shelter or sign
  (its frame in the street space), not on whichever part lay under the click. One selection at a time. It is dismissed
  by a click on empty space, a second click on the same thing, Escape, or selecting something else; it fades when its
  thing leaves the screen (and returns with it). Dragging, wheel and pinch zooming and a long press do not dismiss it:
  a click is a pointer that moved at most 5 px (touch 10 px, pen 7 px) and was down at most 450–500 ms, and a second
  finger makes the gesture a pinch. Hover (mouse only) sets the cursor to a pointer over something selectable; it
  waits for the pointer to pause (90 ms), runs at most once per frame, and never while a button is down, the camera is
  moving, or on touch. Survey mode keeps its own picking, outline and inspector.
  **The hook of the details** (built, see "Details" below): the document gets a `selection-change` event, with
  `detail: {id, type, title, subtitle, feature, record}` (or `null` when dismissed); the name's element
  (`#selection-name`) carries `data-selection-type` and `data-mode`, and `window.__viewer.camera.selected()` returns
  the present selection. The card can grow from that element without touching the picker.
- **First impression.** The opening postcard leads the first visit. Later loading screens pair two street
  names with English glosses from the city profile and show the current loading step. Movement, zoom and
  object selection each retire their own instruction. Session storage (`entry-hint-seen`) remembers completed
  actions for this visit. **Who made it?** opens a credit sequence on the live map. The producer stays visible
  while eight cards rotate. Pause or step through them, or select **Data & licences** at any time. Reduced
  motion starts paused. The city profile lives in `configs/vilnius-credits.json`. The source list is generated
  from the active scene and its local fact records. See release checks.
- Flags: `?hud=0` leaves the interface out (comparisons and budgets), `?names=1` (or `0`) sets the map names, `?labels=0` keeps them off whatever the icon says.

### Details

A click shows the thing's **details at the thing itself** (variant C1, chosen on 2026-12-11 from `docs/evidence/ux-details/placement/`): a
short block with the name, the address and the two or three most telling lines of the kind, and "More", which unfolds the rest in place;
on a phone "More" opens the bottom sheet above the time line. In the interface's own language: Barlow Semi Condensed, lamp amber, glyph shadows, **no panel, box, border, backing patch,
dimming or blur** (variant A of `docs/evidence/ux-details/step1/`). What it says is designed in `docs/DETAILS-CONTENT.md` and comes from
the facts bundle of `docs/CITY-FACTS.md`.

- **Short, then more.** On selection the block shows the name (it replaces the name on the map; the ring stays on the thing), the address,
  the lines the kind marks as telling (`SHORT_LINES` and `shortLines` in `details-kinds.js`: a building its state, style and architect, year,
  what is inside, tradition, hours, then height or floors; a stop its next departures, routes and service; a vehicle its next stop, "scheduled to
  be on the road" and its route; a street its length, what runs along it, who it is named after; a monument its artist, subject and year; where
  a kind has fewer than two, its first lines fill in) and "More". "More" or Enter unfolds the rest in the same block: the other lines, the one
  city line, the timetable note, the story slot, the sources folded under "Sources N"; "Less", Escape or Enter fold it back. A second Escape, a
  click on empty space, a second click on the thing or another selection dismiss the selection. A new selection starts folded and from the top.
  The search open folds an unfolded block. Phone: the short block at the thing; "More" opens the bottom sheet, its close mark folds back.
- **Where it stands** (`hud/details-place.js`, pure, unit-tested): never over the thing's screen box (a building's footprint from the ground to
  its tallest part, a vehicle's body, a small box around anything else, projected per frame without layout). Above the thing on the name's own
  leader when there is room; otherwise beside it on the freer side, 22 px from it, top-aligned with the roof and joined by a thin leader of its
  own (the side chosen after clamping to the screen); below as the last choice. It keeps its side while that side stays on the screen and clear
  of the thing (no jumps as the camera turns); a change of side moves with a 0.22 s ease. **A plain click never moves the camera**: when
  nothing stands clear, the short block takes the place where it covers the least of the thing, never over the thing's mark, always on the
  screen and off the HUD controls (beside it, else a corner of the free screen; a thing larger than the free screen in both directions
  leaves it in the top-left corner). Only More may move the view: when the unfolded block finds no clear place, the camera eases the anchor
  once per unfolding to where the block can stand above it (a pan only, instant under reduced motion); Less does not move it back. On a
  phone More opens the sheet and the camera lifts the thing clear of it (`docs/evidence/ux-details/c1/PLACEMENT-EDGES.md`).
  Decided by Viktoryia on 2026-12-11: the sheet keeps its zoom-out; a thing filling the frame keeps the block in
  the corner, no silhouette test; a click does not move the camera.
  Per frame the block and its leader change only
  transforms; the block's size, the reserved edges (search, map tools, time line) and the view are measured on show, on new text and on resize.
- **The structure of every view** (`game/src/hud/details-kinds.js`): header (kind, name, address, or "beside <address>", or "part of <address>"
  for an inherited one); at most **four lines** about the thing and its place, of which at most **two are about the place** (street with its
  length and what runs along it, nearest stop with its routes and distance, district): a richer thing spends its lines on itself;
  **exactly one city line**, labelled "In <city>"; at most one story; for vehicles and departures one quiet line that the view follows the
  timetable for the scene's date, not a live position; the source lines. A line is `label (quiet) · value · sign · footnote mark`.
- **Always something.** A selectable thing never opens an empty view: where there are no lines of its own, the place lines and the city line
  answer; a thing with only place lines still opens. A stop the timetable does not know shows no thing lines but still answers with its city
  line. Without a facts bundle a scene shows only what it carries itself (hours, an observed height) and a thing with nothing has no mark.
  **Outbuildings** (garages, sheds, footprints under 60 m², flagged `outbuilding` in the facts) are not selectable: the picker loads the tile's
  facts first and treats them as empty space, as it does the far massing houses (`?massing=1`, no picking there either).
- **Data.** One small adapter, `hud/facts.js`: the bundle is found from the scene manifest (`facts: {file}`, relative to the scene) or from
  `?facts=<url of manifest.json>`; one file per 500 m tile is loaded on demand (the camera asks for the tile under it and its neighbours a moment
  after it rests; a click waits for its own tile), at most 16 are kept, `city`, `routes` and `sources` load once. The tile of a thing is found
  from its place on the **bundle's own grid** (the manifest's `scene.origin` and `tile_size_m`), so it does not depend on the frame of the scene
  that is open. The scene stays the source only for what is live: next departures of a stop, a bus's next stop with its time and its state.
  A view opens in about a millisecond once its tile's facts are loaded (`camera.details().openMs`); a first view that finds its tile not yet
  loaded is built again when the file arrives. `camera.factsStats()` reports fetches, bytes and load times.
- **The city line** (`hud/city-pool.js`): a pool that **belongs to the kind**, written against the keys of `docs/CITY-FACTS.md` (an entry whose
  facts the bundle lacks is not in the pool). Vehicles and stops get transit lines (vehicles scheduled to be on the road now, the timetable's peak, the busiest route,
  platform or stop name, route lengths, trips); streets get street lines; buildings get building and district lines (the tallest and the count
  on this map, the district's registered buildings and platforms, the districts' extremes). An address count never reaches a vehicle or a stop. Only a
  kind whose pool the bundle leaves empty (monuments, fountains, water) gets the general line. Rotation: an entry related to a measure a line of the view used is preferred; otherwise the next, from an
  index derived from the feature id (stable across sessions); never an entry seen in the last three views; a "right now" entry at most every third
  view. The same selection keeps its line. Nothing in it names a city: the label is the city's name from the scene's facts (the locality of the
  streets of the tiles loaded), else the scene title.
- **Ranks only when sharp.** A rank ("18th longest of 2,818", "the most of 1,522 platforms") is said only when the thing is in the top or bottom
  tenth of its set; otherwise the plain number, or nothing (`rankText` in `fact-text.js`). A street's number of addresses appears only in a street's
  own view; a building's street line gives the street's length and what runs along it (routes, stops), not an address rank.
- **Shadow room.** Every box that clips text (the scrolling body of the details block, the search results) keeps `--ui-shadow-room` (18 px: the
  widest glyph-shadow blur plus half the edge) inside its edge as padding and gives it back with a negative margin, so the glyph shadow and edge are
  never cut and the text does not move; the block's fade masks leave that room transparent at a cut edge. `check-hud` measures the painted extent of
  every text line against its clipping box.
- **Footnotes.** A small superscript mark after a fact and quiet source lines at the bottom of the unfolded block, folded under "Sources N" (12.5 px, the colour and glyph shadow of the map credits, no rule or box), built
  from each fact's `source`, `date` and `status` (`hud/fact-text.js`): a recorded value reads "Address Register, Centre of Registers, 1 Dec
  2026"; a derived one "counted from the JUDU timetable for 4 Dec 2026" or "counted on this map"; an estimated one "estimated from …"; a curated one
  "…, reviewed 5 Dec 2026". Identical sources share one mark; numerals are consecutive in order of first appearance; **no line ever leaves the view
  for the sources**: past four source lines, lines of one publisher and date share one footnote, and beyond that the list is longer (the block
  scrolls). A mark after a value ending in a digit has a thin space before it ("pr. 7 ⁵", not "7⁵"). **Method** shows only on demand: a tap on a sign or a mark shows the status in words, the source and the method of that value. The
  source lines fold under one tap ("Sources N"), on the desktop and the phone alike. Only an estimate carries a sign (`~`); a derived value is cited in its source line, which says "counted from …" for a count and "derived from …" for anything else worked out. All source lines are reachable by scrolling and are never under the fade at the end of the column.
- **Wording that follows from how facts are counted.** Stops count *departures*; "now" counts exclude vehicles waiting at a terminus, and they are the timetable's, not what is drawn
  (vehicles run late in the game and one layer draws only part of the fleet), so a bus view says "one of 10 *scheduled to be on the road* on
  this route" and the city line "<n> trolleybuses are scheduled to be on the road now"; a stop with night routes says it is served through the night and gives first and last for the
  daytime service only; views that say "now" for vehicles carry the timetable line.
- **Streets in plain words.** A street's surface is said only through a word list (`SURFACE_WORDS` in `details-kinds.js`: "Stone setts",
  "Cobblestones", "Paving stones" …); an ordinary surface or a value with no word is not shown, never the raw tag. A street's number of addresses is
  shown only with a sharp rank; a bare count is not. A building's street line is left out when it would only repeat the street of its address.
- **A click selects what is drawn at the pixel.** A click on a far (HLOD) surface waits (at most 4 s) for the leaf tile under it, and a refined
  pick that lands more than 12 m behind the far surface resolves to the far surface's own thing; so a click while tiles and facts are still
  loading never selects what lies behind a building. `check-hud.mjs --only pickstable` clicks a fixed pixel of a fixed camera at 12:00, 15:50 and
  22:00, with and without `?facts=`, on a first load and warm, and requires the same thing each time. Without `--pick-cam` and `--pick-at`
  the case comes from the scene: its home view and the building nearest the middle (by id). The Vilnius regression case is the cathedral roof:
  `--pick-cam 25.28735,54.68582,900,0,55 --pick-at 428,290 --pick-want "katedr|cathedral"`.
- **Heights and floors.** Only an observed (published) height is shown; estimated and synthetic heights never, including those that agree with
  the model. Floors are shown with their yardstick ("5 floors, like 125 of the 321 multi-apartment buildings in Lazdynai") and hidden for worship,
  towers, halls, stations and arenas and where an observed height exceeds floors × 5 m; a bare storey count is dropped.
- **Filler is not shown** (the "Never" column of `docs/DETAILS-CONTENT.md`, 3.4): roof shape, footprint area, "modelled from", registered
  purpose, lane counts, speed limits, street width, advertising panels, platform codes, the simulated vehicle model, "Travelling", the modelled
  jets of a fountain, the water level. `model.suppressed` lists what a selection hid and why.
- **Links, stories, open slots.** Wikipedia only as a link (Wikidata sitelinks; no article text). No story ships yet; the story slot (`story`
  in the facts, or `properties.details.stories` on a scene feature), its mark on the name and the amber rule above it stay, so a curated story
  appears with no code change. The harness's other open slots (`properties.details.use`, `lit`) are read the same way.
- **Actions** (nothing else): from a stop, a tap on a route highlights its shapes on the map (one mesh, replaced by the next, gone with the
  selection); from a bus, a tap on the next stop selects that stop, offered only where its platform is on the map.
- **Per-kind description, city-independent.** `DETAIL_KINDS` in `details-kinds.js` holds one reader per kind (building, stop, vehicle, street,
  bridge, monument, water, fountain; landmarks, education and fuel are buildings); a second city gets the same views from its own facts
  bundle (`docs/CITY-FACTS.md`, section 8) with no change here.
- **Label first; compact; a long text scrolls.** The block is 264 px wide (at most 42 % of the width); title 21 px, lines 15 px, labels 10 px in
  a 58 px column. A line is a quiet small-caps label, then the value. Unfolded, the block may take the whole free band between the search and the time
  line, so every row and the city line show whole when there is room (a 45 % cap cut the bell tower's stop row and hid its city line
  on 2026-12-11). Past the band the body scrolls inside with the shadow room; it is cut after a whole row, the last row sharp and nothing
  of the next showing under the controls. The phone's sheet keeps the space above the time line, and the camera lifts the selected
  thing clear of the sheet by its screen box (zooming out first when the thing is taller than the room above the sheet).
- **Per-frame cost.** While the camera moves, the name writes its ring's transform each frame (its text's too when no block carries it),
  the block writes its own and its leader's transform, and the map labels read `canvas.clientWidth` after them; nothing else is written
  per frame. The name alone costs about 1.6 style recalcs per frame on a busy view: that is the HUD's own cost, not the block's.
- **Hooks:** `selection-change` carries `id`, `official`, `architecture` and `modelTop`; `selection-refresh` (a moving thing's record changed)
  and `details-change` are new; `window.__viewer.camera.details()` returns the open (unfolded) state, `shown`, `state` (short, full, sheet),
  `placement` (above, right, left, below), the model and the opening time; `camera.thingScreen()` the thing's screen box and anchor;
  `camera.frames()` the number of frames rendered (`check-hud.mjs` counts draw calls per rendered frame); `camera.factsStats()` the facts adapter's counts.

### Street names: one language rule per city

`"street_names": "local" | "en"` in the city configuration (default `local`: the name as it is in the source data,
OpenStreetMap `name`; `en` prefers `name:en`). `harness/geography_osm.py` applies it to roads and paths when the
geography is built, so a bundle never mixes forms (before the rule, `name:en` won where it existed, so "Gediminas
Avenue" stood among "Žygimantų g."). For a bundle built earlier, `./city street-names <bundle>` re-resolves the names
of its road and path features from the cached OpenStreetMap extracts and rewrites its tile files in place (the files
keep their names, so a bundle's hashes no longer match its content: export the tiles again when convenient).

### The places of the experience block

`./city experience <area>-tiles` adds `places` and `places_source` to the block (`harness/experience.py`):

| Field | Default derived from the data | Override in the configuration |
|---|---|---|
| `places` (id, kind `landmark` or `district`, name, lon, lat, distance_m, heading_deg, tilt_deg, view) | The landmarks nearest to the home view (8), then every district of the base layer inside the camera bounds, nearest first. A landmark's pose comes from its curated camera (eye or offset); a district is framed from about half its side (700 m to 3 km) | `"places": [{"landmark": id}, {"district": name}, {"districts": "all"}]`, in the order to list; `"name"` renames an entry |

District names and label points come from the base file (`./city base`), so run `./city experience` again after
`./city base` or after a re-export of the tiles. A district label point is the base file's; for a large outer
district it can lie far from where people think of it. Unknown ids and district names are errors.

### Steps for a new area

1. Build the area with tiles and its base layer (sections 1 and 2), then `./city experience <area>-tiles`.
2. Open it and press `/`: the short list should show recognizable places, each flying somewhere sensible. If it
   does not, list them under `"experience": {"places": [...]}` in the configuration and run the command again.
3. Set `"street_names"` in the configuration if the city is not to use local names.
4. Open the arc and drag the sun across the day at the home view and at street level; look at the names by day and
   by night and over the palest ground.
5. Run `node game/scripts/check-hud.mjs --url "<preview URL>" --shots <dir> --out result.json`
   (`--only places,enter,time,...` runs sections).

### Checks

Automatic:

- `node game/scripts/check-hud.mjs --only pickstable --url "<preview URL>"` also checks that a plain selection leaves the camera pose as it was (on west the case is the TV tower from the home view).
- `node game/scripts/check-hud.mjs --only details --url "<preview URL>&facts=<facts manifest URL>"`: the details block at the thing never covers the thing or leaves the screen (close view, far view, three edges), unfolded shows every row and the city line whole when the free band has room (the bell tower included) and never puts a text row under the controls, keeps its side over a slow orbit, adds at most 0.25 style recalcs, 0.05 ms and 0.25 layouts per frame over the name alone on the same orbit, and on `?profile=low` with the load under 4 keeps style plus layout within 0.5 ms per frame; every kind opens a non-empty view with a city line and at least one footnote, label first, above the time line, a long story scrolls inside with a fade, the city line rotates, outbuildings are not selectable, a tile's facts load once; (Enter, a second click on the name), say real values only, are bare, leave the selected thing in view, close to the name alone, cost under 50 ms; a stop's route and a bus's next stop are tappable; by touch at 390 px the sheet leaves the selected thing clear once the camera settles (add `&profile=low` to `--url` for the low profile). `game/scripts/details-mocks.mjs` made the step 1 mockups.
- `node game/scripts/check-hud.mjs` checks the title, independent entry hints across a reload, the absence of the
  survey switch in the game, bare icons of at least 40 px, the short list from the block, no kind under a heading, no name cut off, the
  list clear of the time line; search without diacritics and within a frame; Enter by a typed query, typed at once,
  the arrowed short list, an arrowed result, a hovered result, the form's submit and a keyCode-only event (each lands
  on the place and does not reload the page); the closed time control is one row (also on a phone), the arc opens on
  a tap and closes with Escape, a click elsewhere, a camera move and the search; round 5 (`--only polish`, at 800x600 and
  at phone width): a whole compass whose needle turns while its ring stays, no pseudo-element painting a gradient or a dark
  block behind text or icons, the sun marker and the hour off the credit line, the open arc at thirteen hours of a real
  drag (nothing crosses the line; Dawn, Noon, Dusk and Night touch neither the sun, each other, Now nor the corner icons),
  search rows in one rhythm with the kind on the name's line and long names wrapping inside their row, "Gediminas Hill"
  a Place and advertising captures not offered; selecting: a street with nothing under its name, a building's address
  under its kind, a stop's marker on its own frame, at most two draw calls while a building is selected; contrast
  measured on the halo each glyph sits on; dragging the sun (mouse and touch)
  moves the clock with at most one lighting step per frame; keys, the marks, Now; the game starts at the city's time
  now whatever the viewer's time zone (two zones), dragging leaves live mode, Now restores it, and a link made live
  opens live; the Names icon (off by default, on, remembered, in the link); selecting: ground, a lamp and a tree select
  nothing, each kind shows a real name or kind, the four ways of dismissing, a drag, a wheel zoom and a long press keep
  the selection, one pick per click, hover only after a pause and never in a drag, no added draw call and no growth
  after 100 selections, and the same by touch; the address bar and a page opened on it; a fixed pool, transform-only positions, a street named once, the Cathedral's name on the
  Cathedral at the home view and close up, none at the strategic height; the contrast of type and icons over the
  brightest roofs and the palest ground at 11 views; no frame of the interface's own, no added draw call; the cost
  of a drag with names on and off.
- `node --test game/tests/*.test.js` (`hud-places`, `hud-share`, `hud-day`, `hud-labels`, `hud-anchor`,
  `hud-selectable`, `entry-hint`) and `.venv/bin/python -m unittest tests.test_experience tests.test_street_names`.
- `node game/scripts/hud-shots.mjs --vilnius <url> --west <url> --out <dir>` writes the review screenshots.

Needs a person:

- Whether the places are the ones a visitor would look for, and whether each flight lands on something that
  reads as that place. Whether the names, by day and night, help or crowd the city.
- Dragging the sun on a laptop and a phone: whether it feels immediate and the light changes smoothly.
