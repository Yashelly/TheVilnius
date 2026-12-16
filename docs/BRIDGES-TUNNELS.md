# Bridges and tunnels

Every mapped bridge, viaduct and tunnel of the municipality is inventoried from OpenStreetMap. Each structure the 3D scene holds is then measured against what the game draws and where it puts vehicles. A gate keeps the count of flagged structures at zero, or at a reviewed list. The procedure works for any city with an OSM extract and a district layer in its source cache.

## Commands

```sh
./city structures vilnius --offline              # inventory -> docs/evidence/bridges-tunnels/structures.{json,tsv}
node game/scripts/check-structures.mjs --bundle generated/vilnius-tiles --out <dir> --gate
node game/scripts/capture-structures.mjs --url <preview url> --stops <stops.json> --out <dir> --time 14:05
node game/scripts/perf-structures.mjs --url <preview url> --stops <stops.json> --only a,b,c --profile low --out perf.json
.venv/bin/python scripts/boundary-cuts.py > boundary-cuts.json   # atlas ways cut by the municipal boundary
python3 scripts/structure-stops.py --bundle <tiles> --measure <dir>/measure.json --ids <id>:<label>,... > stops.json
```

`--gate` exits 1 when a structure is flagged and is not in `configs/vilnius-structure-review.json`. An entry there is a review decision with its reason. It changes nothing in the scene. The measurement takes about 10 s for the city on an M4 Pro.

## Inventory (`harness/structures.py`)

- **Members.** Ways with a road, rail, tram, cycle or foot class and `bridge=*` or `tunnel=*` count. Proposed, construction and abandoned ways do not. Building passages, waterway culverts and `covered=yes` are counted in the provenance but not listed.
- **Grouping.** Members join into one structure when they share a node or lie (half or more) inside the same `man_made=bridge` outline. They also join when they share a `bridge:name` / `tunnel:name` within about 130 m. The structure id is `<kind>-way-<lowest way id>`.
- **Fields.** Each row has:
  - its name, OSM type and travel modes,
  - what it crosses (water, rail, tram, road or path ways at another layer that it crosses, not ones it meets),
  - its length (the longest merged chain of member ways) and its lanes,
  - its layers and levels, its ways and outlines, its municipal districts, its centre and its box.
- **Status.** Names, tags and ids are observed. The grouping, length, crossings and districts are derived. OSM gives no deck heights, clearances or structural types for most structures.

## Measurement (`game/scripts/check-structures.mjs`)

The script loads a tiled bundle with the game's own `computeTile` in Node and samples every 2 m along each mapped way of a structure. It records:

- **drawn:** the top of the drawn street, deck street, bridge ribbon, outline paving or structure model at the point. Each triangle is attributed to the feature it was drawn for.
- **vehicles:** the height the game gives a vehicle there, for each of its three systems:
  - **lane simulation:** `model.roadDecks.get(lane.deck)`, else the terrain,
  - **estimated flow:** `deck_outline_id ?? id` of the geography road,
  - **transit:** the lane deck, else a modelled deck outline under the point.
- **ground:** the terrain. The span reference is the straight grade between the ground at the two ends.

Vehicle offsets are measured from the street convention: a street is drawn 0.62 m above the surface its vehicles are placed on, so 0 means "as on any street".

| Flag | Rule |
| --- | --- |
| Vehicles under / above the deck | 3 samples or more where a vehicle is more than 0.5 m from the nearest drawn top, with a drawn top above it (under) or not (above) |
| Lane deck not in the scene | A lane's `deck` names no deck profile of the bundle |
| Deck follows the valley floor | Over a dip (reference 2 m or more above the ground), more than 10 % of samples drawn more than 1 m under the reference |
| No drawn surface | More than 20 % of samples with nothing drawn |
| Step at a deck end | The height above the local terrain 0.5 m inside the end differs by more than 1 m from the approach 1.5 m outside it |
| Cut at a district boundary | A lane of the structure ends at an atlas cut vertex (negative id) |
| Cut at a detail-scene boundary | A bridge way drawn as continuation pieces (reported for tunnels too, not flagged: tunnels are not drawn) |
| Drawn twice | 5 samples or more where one way has tops from two generators within 0.5 m |
| Vehicle through the deck | Where a drawn road, railway or path passes under a bridge: the deck's lowest drawn part minus the crossed way's carriageway is less than the tallest vehicle there (lorry 4.0 m, bus 3.4 m, trolleybus pole on its wire 5.6 m, train 4.7 m, cyclist 2.5 m). The result is in `clearance.md`, worst first. |
| Road clearance under 4.5 m | The same measure over a road, when it is not already a pass-through |
| Transit in the open over a tunnel | A transit lane through a tunnel in lane coverage. Private lane cars never enter tunnel lanes (`traffic-demand.js` `privateTraffic`). |

Each tunnel end that meets an open way is recorded in `tunnel_ends` with the decision `geometry.js` made: into ground, into a structure, under a bridge, or unresolved. Unresolved ends get nothing and are not flagged.

The results are `measure.json`, with per-structure holdings, measurements, a height profile every 10 m and flags, and `measure.md`, the city table, worst first.

## How the game draws a structure now

- **One deck profile for drawing and driving.** A deck has one function of `(x, z)` in `roadDecks` under the id its vehicles carry. Its road top is drawn 0.62 m above it, like a street above the terrain:
  - a modelled outline (`deck_axis`),
  - a standalone or profiled deck,
  - a named deck,
  - every other bridge centerline.

  The former 2.8 m lift is gone. It stood every generic, standalone and named deck 2.2 m above its approaches, with vehicles on the ground underneath.
- **Profiles.**
  - A generic centerline follows `max(terrain, grade between its ends)`.
  - A centerline that ends on a modelled deck (a ramp) starts at that deck's height there.
  - A profiled deck never sags below the grade between its ends, so a configured rise over a cutting is measured from the cutting floor.
  - An outline without an axis or a centerline of its name takes the profile of the nearest bridge centerline inside it. It is no longer draped over the valley.
- **Ribbon width.** A generic ribbon is as wide as its carriageway estimate (`width`), not 6 m.
- **Lane decks.** The city lane network is compiled from the street atlas, whose features are `osm-way-<id>-road-<n>`. At tile export, and in `./city traffic-network` on a tiled bundle, `bind_scene_decks` points each bridge lane at the deck the tiles draw for its way. A bridge lane whose way is not drawn keeps no deck.
- **Municipal boundary.** The atlas clips ways to the district union after closing hairline gaps between districts (0.5 m). The Karaliaus Mindaugo way is no longer cut in two along the Neris.
- **Clearance.** A generic, standalone, profiled or named deck is raised where its underside (0.72 m below the profile) would leave less than the clearance a crossed way needs: 4.6 m over a road, 5.7 m under a trolleybus wire, 5.0 m over a railway, 2.6 m over a path. The raise peaks at the crossing, falls to 0 at both ends and is capped at a 10 % grade. Configured decks (`deck_axis`) are left as configured.
- **Ground under bridges (`harness/terrain_crossings.py`, derived).** At every district build, where a mapped road, railway or path passes under a mapped bridge:
  - **What it changes.** The ground along the crossed way is lowered to the depth its clearance needs below the deck's underside. The record is in the scene's `metrics.geography.terrainCrossings`.
  - **Limits.**
    - Full depth within one lattice step of the crossed way and of the deck's footprint.
    - Back to the original ground at 5 % along the way (never beyond 150 m) and on a 1:2 side slope (never beyond 15 m beyond full depth).
    - Never deeper than 9 m, and never more than twice the depth the street needs.
  - **What it never moves.** No node within 8 m of a bridge end or bank sample, within 25 m of mapped water, or within 1.5 lattice steps of a building footprint.
  - **Coarse lattices.** A lattice coarser than 12 m (the Skadi mosaic, about 18 × 30 m) is resampled bilinearly to 10 m first.
  - **Switches.** `"terrain_crossings": false` in a configuration, or `CITY_TERRAIN_CROSSINGS=0`, builds without it.
  - **Checks.** `scripts/terrain-diagnosis.py` says, for every failing crossing, which source the ground has there and whether the 2 m lidar holds the separation. `scripts/terrain-crossing-check.py` compares two builds: buildings, water levels, street grades and data size.
- **Decks that read as roads.** Every bridge centerline without its own recipe gets a deck street like its approaches: carriageway, marks, and sidewalks where mapped. Outside an outline it also gets a shell: slab edge, underside and a plain parapet 1 m above the street. Inside an outline without an axis, the outline is the slab, drawn just under the street, with parapets along its long sides; its ends stay open to the approaches.
- **Tunnels.**
  - Tunnel ways are not drawn, and no vehicle is drawn inside them. The estimated flow ends at the portal, and private lane cars never enter.
  - A portal is drawn only where a road or rail tunnel end meets an open way and the tunnel enters something:
    - **A drawn building over its first 12 m:** a plain dark opening in the facade, 3.6 m high on service roads and 5.0 m on others, with no headwall. This covers building passages and garage ramps.
    - **Ground rising 3 m or more within 30 m:** a dark mouth with a concrete headwall.
  - Under a drawn bridge, or where neither exists, nothing is drawn. Footway underpasses get nothing.

## Review procedure for a new district

1. Rebuild the inventory if the OSM snapshot changed, then measure the bundle with `--gate`.
2. Capture each flagged structure with `capture-structures.mjs` from the gameplay camera at 14:05, before and after the fix. Number the marks: 1 is the middle of the deck (or over the tunnel), 2 and 3 are the ends.
3. Fix the cause in the generator or in `geometry.js`. Add a review entry only with a reason, and remove it when the cause is fixed.
4. Record the result and the next untested area in `docs/STREET-ROLLOUT.md`.
