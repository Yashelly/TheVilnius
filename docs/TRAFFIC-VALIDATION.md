# Road traffic validation

The hourly flow, per-view counts and frame timings below describe the recorded build identified in each experiment. The subsequent driving review measures actual private-car and bus model envelopes, speeds, stopping and release in the game. Vehicle interaction review

## Fixed camera and local access replay

On 5 December 2026 the baseline and revised model replayed the same packaged GTFS day, Friday 4 December, from 08:00 to 08:06 local time. Each run sampled all private cars within 300 metres every two seconds, including cars outside the camera frame. A long stop means one continuously observed ID stayed within two metres of an anchor position for at least 180 seconds. Each service-road sample is one car seen on an OSM `highway=service` segment at one sample time. Counts depend on both route choices and time spent on those roads.

| Centre | Cars stationary ≥180 s, before → after | Service-road samples, before → after | Distinct cars, before → after |
| --- | ---: | ---: | ---: |
| Konstitucijos | 108 → 14 | 5,211 → 116 | 705 → 189 |
| Cathedral Square | 0 → 0 | 1,632 → 11 | 388 → 40 |
| Lazdynai | 28 → 5 | 8,400 → 123 | 447 → 70 |

The reduced frequency of service-road poses is a change in model behaviour. There are no courtyard counts against which to validate an absolute number of trips. Cathedral's longest observed wait fell from 156 to 56 seconds. In Lazdynai two buses on route 69 and a private car competed for space across adjacent junctions. Checking the next junction before releasing a car onto the short link reduced the longest observed wait from 360 to 244 seconds. Some cars remained stationary throughout the six-minute sample elsewhere. The Green Bridge transit diagnostic also tests two dated services against route checkpoints using actual accepted progress. Both trips were still short of their checkpoint after eight simulated minutes. Green Bridge trip progress Baseline data · Konstitucijos · Cathedral · Lazdynai

The browser check uses a fixed gameplay camera, the normal traffic worker and stable vehicle IDs. The first 12 seconds run at 1×. The remainder advances the live clock in five-second increments, waiting for the worker after each increment. An ID leaving the camera ends its stop observation. A separate check counts IDs that briefly disappear and return within three metres during the continuous 1× sample. At Konstitucijos all 65 observed IDs moved at least two metres over the recording. The longest sampled stationary interval was five seconds. There were zero near-stationary reappearances in the continuous sample. At noon all 19 observed cars moved at least two metres in 12 seconds. Fixed camera results · Other view checks · Municipal bundle · Daylight view

From the repository root, build the selected scene, build the viewer and start its preview. Use any configured scene, its date and a point within its lane coverage.

```sh
./city build pilot --offline --tiles
npm --prefix game run build
./city preview pilot --port 8897
```

In another terminal run the following. Both scripts accept scene-specific thresholds for automated checks.

```sh
node game/scripts/check-traffic-liveness.mjs --scene generated/pilot/scene.json --center 25.27826,54.695351 --seconds 360 --max-long-stops 18 --min-transitions 300
node game/scripts/check-traffic-liveness.mjs --scene generated/west/scene.json --center 25.2137,54.6829 --max-long-stops 6 --min-transitions 200
node game/scripts/check-traffic-camera.mjs --url 'http://127.0.0.1:8897/?scene=/generated/pilot/scene.json&view=konstitucijos-road' --at 2026-12-04T08:00:00+02:00 --seconds 360 --max-long-stops 0 --output output/playwright/traffic-liveness/central-camera
```

## Reproduction

Build the scenes and the game, then run `./city preview pilot --port 8996`. Run the following in the repository root. Start the browser measurements sequentially on an idle host.

```sh
.venv/bin/python -m docs.evidence.check_traffic_calibration --offline --scene generated/pilot/scene.json
node game/scripts/check-traffic-behaviour.mjs --model-only --seconds 3600
node game/scripts/check-traffic-behaviour.mjs --url http://127.0.0.1:8996 --trajectory output/playwright/traffic-validation/trajectory.json --no-benchmark --output output/playwright/traffic-recording
node game/scripts/check-traffic-behaviour.mjs --url http://127.0.0.1:8996 --trajectory output/playwright/traffic-validation/trajectory.json --benchmark-only --full-hd-canvas --output output/playwright/traffic-fullhd
node game/scripts/check-traffic-behaviour.mjs --url http://127.0.0.1:8996 --trajectory output/playwright/traffic-validation/trajectory.json --benchmark-only --full-hd-canvas --uncapped --output output/playwright/traffic-fullhd-uncapped
```

The browser tests use the published preview, a fresh browser context, the production simulation and the normal street camera. The recording uses a closer orbit at the south landing to show the turn and the signals. The benchmark keeps the normal sidebar and adjusts the browser window to 2230 × 1148 so the actual WebGL canvas is 1920 × 1080 at DPR 1. Browser animation frame intervals measure scheduling and presentation together. Uncapped Chromium removes the requested browser frame-rate limit, while the app retains its ordinary on-demand rendering and vehicle update rate.

The deterministic replay samples built vehicle poses every 0.5 seconds, matches consecutive IDs and verifies the mapped right turn from OSM way 4914201 to 4925914 via node 31453226. The bumper clearance diagnostic uses consecutive vehicles assigned to the same lane. It cannot determine cross-lane collisions. A red wait episode counts sampled time spent nearly stationary near a red approach before the condition ends. It does not measure total signal delay. Virtual passage probes snap to directed road segments associated with the detector reporting geometries. The instrument's exact measurement cross-section and lane coverage are unavailable.

The traffic inputs reproduced from the offline cache for all three builds. For pilot, west and the municipality, the road profile matched and the lane package and operating-day GTFS were byte-identical. The municipal lane package SHA-256 was `9ef874bffc4542543f95867aee3386f98a58d46ece66578f0b231bee413380ce`, with 7,940 directed lane segments and 12,552 legal movements across the configured detailed windows. The complete pilot scene also matched. Other ongoing scene edits affected full-scene comparisons for west and the municipality.

## Observed demand and timing

The prior-week check compares 165 common weekday/hour bins from the same five reporting corridors. Median absolute normalized demand error is 0.0233, and mean error is 0.0497. Three hourly bins lack the reference divisor in the hold-out and are excluded. This comparison checks the shape of the hourly input. Directional virtual probes independently check what the cars actually do with that input.

The TomTom Friday benchmarks for the whole City area are 17 minutes per 10 km at 03:00 and 26 minutes at 08:00, equivalent to roughly 35 and 23 km/h. The pose-speed metric in the simulator includes vehicles waiting in the 420 m test area and is sensitive to how long each car remains in that area. The city reference includes origins, destinations and road segments beyond the bridge. [TomTom Vilnius Traffic Index](https://www.tomtom.com/traffic-index/city/vilnius/)

Historical 1G GPS remains a separate public-transport timing spot check. The GPS API has no observations for the December 2026 scenario date, and its August 2025 sample is too small to estimate a local signal delay. Historical timing and detector input evidence

## Lane model replay

The deterministic test used the built pilot network and its scheduled transit leaders. Separate 03:00–04:00 and 08:00–09:00 simulations started from the same model and clock rules. The recorded minute and hour windows describe Friday, 4 December 2026 in the simulator. The hold-out observations are from Friday, 27 November 2026.

| Detector | Travel direction named by JUDU | Model 03:00 / 08:00 | Observed 03:00 / 08:00 | Model overnight share of morning | Model median headway 03:00 / 08:00 |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Upės Street to A. Goštauto Street | 92 / 139 | 17 / 916 | 66% | 28 s / 8.5 s |
| 2 | Žygimantų Street to Žvejų Street | 38 / 68 | 0 / 770 | 56% | 116 s / 8 s |
| 3 | Žvejų Street toward Kalvarijų Street | 7 / 75 | 0 / 422 | 9% | 409.5 s / 22 s |
| 4 | From Green Bridge toward A. Juozapavičiaus Street | 29 / 69 | 27 / 571 | 42% | 93.75 s / 39.75 s |
| 5 | A. Juozapavičiaus Street to Upės Street | 52 / 103 | 9 / 550 | 50% | 56 s / 13 s |

All five probes counted more vehicles and shorter median headways in the morning. The model overestimates each overnight count and underestimates each morning count. The actual overnight share ranges from 0% to 4.7% across the five counters. Absolute capacity and the size of the day–night variation remain uncalibrated. The seven overnight passages at detector 3 yield an imprecise headway estimate.

Overnight and morning mean pose speeds were 8.97 and 1.68 km/h, while mean near-red queues were 10.03 and 72.12 vehicles within 420 m of the south landing. These are local simulation diagnostics. Queue sizes reflect the synthetic controller programs, legal movement constraints and the scenario's arrivals. There are presently no comparable observed queues or phase-specific delays in this area.

The replay counted 91 overnight and 127 morning executions of the specified right turn. The first morning turn occurred at 08:00:37 with its right indicator active before and after the approach-to-exit transition. Median completed red waits were 24.5 seconds overnight and 20.5 seconds in the morning. Across 3,023,324 same-lane pose pairs, observed minimum bumper clearance was 1.60 m. The checker found zero overlapping pairs or backwards travel samples across the two windows. Deterministic replay evidence

## Browser measurements

The pre-LOD benchmark used Chrome 158 and the Apple M4 Pro Metal backend. The actual canvas was 1920 × 1080 at DPR 1 during live 1× traffic on the normal Green Bridge camera, with no external requests or page errors. The standard-refresh run recorded 361 intervals over 6.02 seconds and reached 16.7 ms p95. The uncapped run recorded 442 intervals over 6.01 seconds and reached 18.8 ms p95. These runs describe this host and view. Standard-refresh measurements · Uncapped measurements

The same camera with private vehicles hidden still reached 18.8 ms uncapped p95 across 424 intervals. The active render snapshot reported 549 main-pass draw calls and 2,800,762 triangles, versus 444 calls and 2,657,198 triangles with private vehicles hidden. Street scene, public transport and city clock remained active in both runs. Private traffic hidden baseline

The 16-second recording captures five expected right turns and samples the right indicator before and after each crossing of the junction. The separate daylight frame verifies a pedestrian crossing within 40 m of the junction and 19 energized municipal signal heads within 45 m at 12:01:54. The signal head positions come from the municipal inventory. Program timing is simulated. The recording loaded viewer `index-DsQHSapn.js` and traffic worker `traffic-worker-D2wSlfDg.js`. Turn recording · Crossing frame · Browser pose and lens samples

In the normal pilot and west cameras the worker sample timestamp matched the requested clock time in each comparison. The visible private-car counts at 08:00 and 03:00 were 64 and 13 in pilot, and 64 and 5 in west. The morning figure is the per-view rendering limit. These counts describe the on-screen budget and nearby traffic, with no conversion to actual flow. The check used the same viewer and traffic worker as the recording. Fresh morning and overnight samples · Overnight frame

## Accelerated private traffic

The close Green Bridge camera reported all 64 nearby private cars in every 100 ms sample during an eight-second window at each speed. At 1× and 60× the detailed lane worker supplied the poses, with maximum sample ages of 0.08 and 5.0 simulated seconds. At 600× the street view showed the labelled **time-lapse estimate**, with a maximum display sample age of 20.1 simulated seconds. That age measures the estimate's display refresh. The atlas also showed the estimate label and 220 nearby cars at the tested zoom.

On pause, the detailed street layer matched the requested timestamp and displayed 64 cars within 67 ms, 61 ms and 1.73 s respectively after 1×, 60× and 600×. Run `node game/scripts/check-traffic-rates.mjs --url http://127.0.0.1:8996` against the built preview to reproduce the check. Clock-rate samples


## Distant vehicle comparison

A paired test built a frozen copy of the same viewer sources with the 32 CSS px ordinary-car cutoff enabled and disabled. Both variants loaded the same pilot scene and the same traffic worker, `traffic-worker-D2wSlfDg.js`. The test ran Chrome with ANGLE Metal on Apple M4 Pro, uncapped at a 1920 × 1080 canvas and DPR 1. Each sample ran for six seconds at 1×. Both cameras displayed 64 ordinary vehicles.

| Camera | Distant vehicles | Main-pass calls, full / distant | Main-pass triangles, full / distant | Uncapped p95, full / distant |
| --- | ---: | ---: | ---: | ---: |
| 08:00 Green Bridge preset | 7 | 539 / 542 | 2,800,784 / 2,786,418 | 18.7 / 18.7 ms |
| 12:00 overview from 1.65× farther away | 33 | 752 / 757 | 2,907,636 / 2,839,386 | 18.7 / 18.8 ms |

The distant meshes reduced geometry by about 14,400 triangles in the preset and 68,300 in the overview. Mixed near and distant families added draw calls. The comparison found no material improvement in p95. The separate ordinary-traffic-hidden benchmark remains at 18.8 ms p95, above the 16.7 ms budget for 60 Hz. In the day views, far body profiles and paint remained recognizable. A browser raycast selected a distant hatchback through the shared vehicle inspector, and hiding ordinary traffic cleared the distant batches. Paired counts, scene and bundle hashes · Full-detail overview · Distant-detail overview · Picking check
