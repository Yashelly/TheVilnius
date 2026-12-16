# Lane traffic

Normal game view uses local traffic by default on high and low profiles when version 2 lane sequences match the network and service date. Use `?trafficPreview=0` to compare against the previous street flow or `?laneTraffic=1` for the older controller. Survey views, the recovery profile and summer without a matching timetable skip automatic activation. See the mobile release checks.

## Where the paths come from

The two offline stages in harness/transit_junctions.py and harness/transit_lanes.py use the existing WGS84 network, timetable and mapped road surfaces. Distances use local projected metres. Stage 1 supplies the connectors and the older single-junction format. Stage 2 attaches the service shapes to the network. The output lists its input hashes, source evidence and modelling assumptions. A stop occurrence on a route can have no matching lane. Keep it on the schedule. Never treat a synthetic stop line, estimated kerb lane, car demand, controller timing or simulated traffic as a live observation. No new GIS source or licence is required.

The viewer checks the network and lane-file hashes, timetable identity and shape geometry. It keeps anchor distances fixed at stops and changes the speed between successive anchors only within the timing bounds. Lane metres on opposite sides of a map segment boundary have different origins. Use spatial endpoint distance and retain the timetable just across a bad connection. Articulated vehicles sample their own path. The default renderer still handles the rest of the city.

The detailed traffic radius is 600 m on desktop and 360 m on the low profile. Beyond that radius the game estimates private traffic. Vehicles prefer other parallel lanes where buses run. Short local starting links can be set aside for terminal queues. These are simulation choices, not legal restrictions. For models with no supplied signal programme the controller fits a shorter phase cycle including the walk and clearance intervals. Do not infer bus compliance from a private car's entry permit. The flow estimate outside the lane network does not use signal phases.

## Reproduction

From the repository root with a built, packaged city:

```sh
Q=docs/evidence/codex-traffic-v3-2026-12-15
SC=/absolute/path/to/vilnius-tiles
G=$(mktemp -d "$PWD/generated/traffic-preview.XXXXXXXX")
./city transit-lanes "$SC" --areas --out "$G/lanes"
export LANES=$(find "$G/lanes" -name 'transit-lanes-????????????????.json')
node "$Q/recount.mjs" game/src "$SC" "$LANES"
python "$Q/stage.py" "$SC" "$LANES" "$G/view"
node "$Q/bubble.mjs" "$SC/scene.json" "$PWD/game/src" 25.2798834,54.690826 600 08:00 10 carBubble,transitFollow
BLOCK=318 node "$Q/bubble.mjs" "$SC/scene.json" "$PWD/game/src" 25.2847,54.6711 600 08:00 9 carBubble,transitFollow
TRANSIT_LANES_BUNDLE="$SC" python -m unittest tests.test_transit_lanes tests.test_transit_junctions
(cd game && node --test --test-concurrency=1 tests/*.test.js)
npm --prefix game run build
python docs/evidence/codex-mobile-traffic-2026-12-14/serve.py game/dist "$G/view/vilnius-tiles" 8963 "$G/server.log"
```

The example uses a local hard-linked preview with an independent manifest. Do not edit the linked assets. The recount is pinned to the reviewed network. For another city or release, check the hashes and supply that network's expected name. While the preview is running, run these from the root with Q as above:

```sh
node "$Q/frames.mjs" output/playwright/traffic-v3/final lanes,prod,low 08:00 bridge,station
node "$Q/frames.mjs" output/playwright/traffic-v3/moving moving 08:00 bridge,station
python "$Q/check.py"
```

See the local review for risks and release criteria. The commands do not update a release lock or publish a city.

## Terminal queues and held frames

The December 15 follow-up uses the same scene, network and compiled routes as the first review. Background trips now take terminal reservations into account when choosing among legal alternatives. An occupied lane remains usable if a driver has no other legal continuation. A camera jump at a paused clock retains existing cars and fills empty links using the table density, the space left between junctions, the profile limit and an eight-second transit forecast.

Reproduce the four cases after the staging step above. Leave `LANES` exported. Run the browser checks against the local server from the first review. Set `CAPTURES` to an empty directory for a new run. Omitting the directory argument to `check.py` verifies the saved evidence. Its assertions cover data integrity and browser invariants. Read the separate `movementMet`, `stopMet` and `removalsMet` fields for the traffic targets.

```sh
CAPTURES=output/playwright/traffic-v4
V4=docs/evidence/codex-traffic-v4-2026-12-15
replay_traffic() {
  node "$V4/bubble.mjs" "$SC/scene.json" "$PWD/game/src" "$1" 600 "$2" "$3" carBubble,transitFollow
}
replay_traffic 25.2798834,54.690826 08:00 10 > "$G/morning.jsonl"
BLOCK=318 replay_traffic 25.2847,54.6711 08:00 9 > "$G/station.jsonl"
replay_traffic 25.2798834,54.690826 17:30 3 > "$G/evening.jsonl"
replay_traffic 25.2798834,54.690826 02:00 3 > "$G/night.jsonl"
node "$Q/frames.mjs" "$CAPTURES/final" lanes,prod,low 08:00 bridge,station
node "$Q/frames.mjs" "$CAPTURES/moving" moving 08:00 bridge,station
python "$V4/collect.py" "$CAPTURES" > "$G/browser.json"
python "$V4/check.py" "$G"
```

## Compact fleet and junction release

See the local comparison and [vehicle references](VEHICLE-FLEET.md#short-buses-in-the-historic-centre). Use the same input bundle and exported `LANES` as above, an unused preview folder, and the repository virtual environment. The staging command reads the source bundle, hard-links unchanged assets, writes a private manifest and derives fresh turn setbacks for the new model mix. Leave hard-linked assets untouched. The production manifest is unchanged.

```sh
V5=docs/evidence/codex-traffic-v5-2026-12-15
V4=docs/evidence/codex-traffic-v4-2026-12-15
V3=docs/evidence/codex-traffic-v3-2026-12-15
export PYTHONPATH="$PWD"
python "$V5/stage.py" "$SC" "$LANES" "$G/compact"
CITY="$G/compact/vilnius-tiles"
node "$V5/fleet.mjs" "$SC" "$CITY"
traffic_replay() {
  node "$V4/bubble.mjs" "$1/scene.json" "$PWD/game/src" "$2" 600 "$3" "$4" carBubble,transitFollow
}
traffic_replay "$CITY" 25.2798834,54.690826 08:00 10 > "$G/morning.jsonl"
BLOCK=318 traffic_replay "$CITY" 25.2847,54.6711 08:00 9 > "$G/station.jsonl"
traffic_replay "$CITY" 25.2798834,54.690826 17:30 3 > "$G/evening.jsonl"
traffic_replay "$CITY" 25.2798834,54.690826 02:00 3 > "$G/night.jsonl"
BLOCK=318 traffic_replay "$SC" 25.2847,54.6711 08:00 9 > "$G/regular.jsonl"
traffic_replay "$SC" 25.2798834,54.690826 17:30 3 > "$G/regular-evening.jsonl"
traffic_replay "$CITY" 25.29036,54.67445 12:03 4 > "$G/centre.jsonl"
traffic_replay "$SC" 25.29036,54.67445 12:03 4 > "$G/regular-centre.jsonl"
python "$V5/compare.py" "$G"
npm --prefix game run build
python docs/evidence/codex-mobile-traffic-2026-12-14/serve.py game/dist "$CITY" 8963 "$G/server.log"
```

With this server running, use the same path variables in a second shell.

```sh
CAPTURES=output/playwright/traffic-v5
node "$V5/buses.mjs" "$CAPTURES/fleet" 12:00
node "$V5/buses.mjs" "$CAPTURES/gate" 12:05
node "$V5/buses.mjs" "$CAPTURES/side" 12:00 .25
node "$V3/frames.mjs" "$CAPTURES/final" lanes,prod,low 08:00 bridge,station
node "$V3/frames.mjs" "$CAPTURES/moving" moving 08:00 bridge,station
python "$V4/collect.py" "$CAPTURES" > "$G/browser.json"
python "$V4/check.py" "$G"
```

## Merge reservations and unbound turns

The December 15 local review uses the same scene as the compact fleet review. No new street geometry or data download is required. Set `ROOT` to a new scratch folder, `CITY` to the staged compact bundle and export `LANES` as above. Use the repository root and its Python environment. Keep the four traffic replays sequential.

```sh
V6=docs/evidence/codex-traffic-v6-2026-12-15
V4=docs/evidence/codex-traffic-v4-2026-12-15
V3=docs/evidence/codex-traffic-v3-2026-12-15
export PYTHONPATH="$PWD"
mkdir -p "$ROOT"
replay_traffic() {
  node "$V4/bubble.mjs" "$CITY/scene.json" "$PWD/game/src" "$1" 600 "$2" "$3" carBubble,transitFollow > "$ROOT/$4.jsonl"
}
replay_traffic 25.2798834,54.690826 08:00 10 morning
BLOCK=318 replay_traffic 25.2847,54.6711 08:00 9 station
replay_traffic 25.2798834,54.690826 17:30 3 evening
replay_traffic 25.2798834,54.690826 02:00 3 night
node "$V6/turn.mjs" "$CITY" "$PWD/game/src" | python "$V6/turn.py" > "$ROOT/turn-after.json"
npm --prefix game run build
python docs/evidence/codex-mobile-traffic-2026-12-14/serve.py game/dist "$CITY" 8963 "$ROOT/server.log"
```

With the same paths in a second shell, run the visible browser checks. Run `python "$V6/check.py"` without a folder to audit the saved measurements.

```sh
node "$V6/overhead.mjs" "$ROOT/after" 12:00
cp "$ROOT/after/buses.json" "$ROOT/overhead.json"
node "$V3/frames.mjs" "$ROOT/final" lanes,prod,low 08:00 bridge,station
node "$V3/frames.mjs" "$ROOT/moving" moving 08:00 bridge,station
python "$V4/collect.py" "$ROOT" > "$ROOT/browser.json"
python "$V6/check.py" "$ROOT"
```
