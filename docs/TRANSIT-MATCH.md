# Transit shapes matched to the street network

Item B of the review on 2026-12-11 (accepted, built in code first; prototype measured when the machine is free).
Code: `harness/transit_match.py`, command `./city transit-match <city>`, pipeline `transit-match` (stages
`psv-graph`, `feed-shapes`, `match`).

## Why

The traffic session counted transit bodies leaving the drawn carriageway by more than half a vehicle width:
62 bus and 37 trolleybus places inside lane-network coverage, 350 and 142 across all drawn tiles. In about half the
places, and in every large one, the cause is the feed's shape itself: a sparse polyline that cuts bends and
interchanges with chords, 50–70 m off the road at Antakalnio / O. Milašiaus, the Laisvės pr. interchange near
54.6816 N 25.2072 E and Geležinkelio g. at the station. The wire continuity check met the same chords on
Žygimantų g. and Kalvarijų g.

## Method

- **Network** (`psv-graph`, Observed): OpenStreetMap ways a bus or trolleybus may drive, read from the city's
  extract. These are the general road classes plus `busway` and `bus_guideway`, with access resolved from general
  to specific (`access`, `vehicle`, `motor_vehicle`, `psv`, `bus`, `trolleybus`, so `access=no` with `psv=yes` is
  open). `oneway:psv`/`oneway:bus` apply, a contraflow bus lane opens the closed direction, and via-node turn
  restrictions apply unless they except `psv` or `bus`. This is not the car graph of the atlas, which has no bus
  mode.
- **Matching** (`match`, Derived): each feed shape is resampled every 20 m. Every sample takes up to six candidate
  positions on directed edges within 35 m. A hidden Markov model scores them: emission by distance (σ 8 m),
  transition by the difference between the network route and the straight step (β 12 m). Routes are turn-aware
  shortest paths, bounded to 2.5 times the step or the step plus 200 m, with a 150 m penalty for turning back.
  Where no route explains a stretch, the run breaks and the feed's geometry is kept for that stretch, reported as
  `unmatched_m`.
- **Output** per shape: the matched geometry ([lon, lat, metres along], the transit file's format), the way
  sequence, `evidence: Derived`, breaks, unmatched metres, matched share, and the largest and 95th-percentile
  distance of the feed from the matched line. The stored file records the feed's URL and sha256, the OSM
  snapshot and the rules; the report lists the 15 shapes that differ most from the feed.
- **Use:**
  - `replace_shapes` puts matched geometry into a transit file and re-projects the stop calls.
  - `--variant-of <bundle>` writes `<out>/variant`, the bundle's scene with the matched transit file (other files
    linked), for the transit carriageway gate.
  - The wire stage reads matched shapes with `trolley_wires.matched_shapes` and refuses them if they were made from
    another edition of the feed. With matched shapes the chord tolerance (`loose_m`) can be switched off.

Only OSM and the GTFS feed are used, so every city gets this in the baseline tier.

**Graph bounds.** The network ends at the city configuration's bbox. Shapes that run beyond it, such as the suburban
bus routes 120, 121 and 67 in Vilnius, keep the feed geometry there. The report counts those kilometres on their own
line (`unmatched_beyond_bounds_km`, `shapes_leaving_bounds`), apart from `unmatched_inside_bounds_km`. A low matched
share on such a shape (bus minimum 0.426) is not a matching failure.

**Opened ways.** A way that carries trolleybus wires is open to public transport whatever its general access
(Derived), unless `psv`, `bus` or `trolleybus` is excluded explicitly. The wires show that a route uses it; in
Vilnius they open terminal yards tagged `access=no`. A way opened by neither tags nor wires can be opened in the city
configuration (`transit_match.open_ways`: way ID and reason, `open_ways_note`: what was checked and when). In
Vilnius one 39 m driveway of the Saulėtekis terminal loop is opened this way. The report lists every opened way
by reason (`graph.opened_ways`), so one OSM note or changeset can be proposed later with the whole list. No change was posted as of 11 December 2026.

## Measured (2026-12-11, integration bundle, OSM snapshot 2026-12-03)

The full feed, 706 shapes and 7,706 km, in one process with other sessions' work running alongside:

| Run | Wall time | Peak memory | Load (1-min) | Stages |
|---|---|---|---|---|
| Cold | 77.6 s | 1.86 GB | 6.9–10.8 | graph 33.4 s, match 40.5 s |
| Warm | 3.8 s | 0.69 GB | | all three from the stage cache |

| Mode | Shapes | Km | Matched share median | Unmatched km inside the bounds |
|---|---|---|---|---|
| Bus | 502 | 5,708 | 1.000 | 2.19 |
| Express bus | 50 | 596 | 1.000 | 0.11 |
| Night bus | 41 | 429 | 1.000 | 0.25 |
| Trolleybus | 113 | 973 | 1.000 | 0 |

- Beyond the bounds: 55.4 km of suburban bus routes keep the feed geometry.
- Stop calls: 0 of 10,801 lost. A call lands a median of 7.3 m from its stop (p99 14 m): the vehicle runs on the lane
  centre, the pole stands on the kerb.
- Inside the city, three places differ from the feed by more than 30 m. At all three the feed is 22–51 m off the
  road and the match is on it.
- The traffic session's gate, on the trolleybus-only variant: trolleybus places inside lane coverage 37 → 23; shape
  cause 15 → 1; "undrawn" 2 → 2; body 19 → 19. The bus control stayed unchanged.

## Out-and-back dips and the gate (2026-12-11)

The first city bundle with matched shapes showed an articulated trolleybus folded about 90° on Kalvarijų g. at
54.6929 N 25.2806 E. Fifteen matched shapes there dipped 7 m into the hall's driveway (OSM way 1194664891) and came
straight back. The feed bends towards the stop pole at that point, and the driveway was the nearer candidate.

- **Scale.** City-wide there were 580 such retraces in 329 of the 706 matched shapes, at 144 places; the feed itself
  has 4. A retrace is the path returning within 1 m of a point after 2–30 m of travel, the transit carriageway
  gate's definition.
- **Cut.** A matched path that returns within 2 m of a point after at most 60 m is cut. The cut repeats until none
  is left, because cutting one can join the two sides of a nested one. On the published match this leaves 0
  retraces.
- **Gate.** `./city transit-match` fails, and publishes nothing, if any matched shape keeps a retrace. Each shape
  reports `excursions_cut`, `retraces` and `reversals` (heading change of more than 150° within 30 m).
- **Reversal.** The heading changes by more than 150° within 30 m of travel, at one sharp vertex or over several
  (a U through a short leg). A turning loop wider than about 30 m is not a reversal.
- **Mid-route reversals take the feed's line.** Where the matched path still reverses more than 80 m from both ends
  (a dead end at a bus station whose real loop OSM does not have), that stretch takes the feed's own geometry: from
  the last vertex before the turn where the path is on the feed's line (within 3 m) to the first vertex after it
  where it is back on it and further along. The path is followed along the feed's line in order, because a
  station's way in and way out often share a street. The feed's line is met 10 m past the leave point and left 10 m
  before the rejoin point, so the step across (up to 3 m) is spread over that distance and not taken at a right
  angle. The replacement is kept only if it leaves fewer mid-route reversals, so
  a turn the feed itself makes stays and is reported. Each shape lists these stretches as `feed_stretches` (metres
  along the matched shape): the geometry there is the feed's, not matched, and off the drawn road. The traffic gate
  lists them as undrawn. Routing round the block where OSM has the loop is a later step.
- **Terminus tails are cut to the outermost stop.** When the timetable is rewritten with matched shapes, a tail
  beyond the first or the last stop call that turns back is cut to that call, and the calls are matched again. The
  timetable's `shapeEvidence.tails_trimmed` lists the shapes.
- **Report and gate.** `./city transit-match` prints, by mode, the reversals, retraces, mid-route reversals and feed
  stretches left after the repair, and the places of any mid-route reversal (`after_repair` in the report). An area
  or city build refuses a match that still has a mid-route reversal and names the places; transit-match itself
  refuses to publish one with a retrace.
- **Before the repair** (match adc6d484…, 2026-12-11), 157 reversals remained after the cut, by the earlier
  single-vertex test: 15 at shape ends and 142 mid-route in 27 places, mostly bus stations and depots. The largest
  was 54.632 N 25.272 E, with 71 shapes. The counts after the repair come with the next run.

## Folds, the apex cut and recorded exceptions (2026-12-12)

The first city bundle with the reversal gate stopped at the build: 222 mid-route reversals in 88 places. The
definition was wrong, not the match. "150 degrees within 30 m" is what a bus does on a small roundabout: the OSM
ring has a radius of 6–7 m, and the heading turns evenly, about 20 degrees every 2.4 m.

- **Fold.** The heading turns by more than 150 degrees within 10 m of travel (`FOLD_TURN_DEG`, `FOLD_WITHIN_M`).
  That is a path radius under about 3–4 m, below the turning circle of any bus. No vehicle can drive it, and an
  articulated body folds on it. Rings and loops turn as far over more than 10 m: they are reported as turns, not
  refused. The values come from the geometry; do not tune them per city by counts. Of the 222 places: 207 were rings
  or loops, 15 folds.
- **Apex cut.** At a fold, the way back is followed while it stays within 8 m of the way out, up to 80 m from the
  apex. The last such point is joined to the way out and the spike is dropped. Two examples:
  - bus 2 a-b at 54.6431 N 25.2795 E, an overshoot of 5.6 m past the junction that comes back 2.7 m off;
  - bus 117 b1-a1 at 54.7035 N 25.1737 E, 31 m out and back, beyond the 60 m reach of the excursion cut.
- **Never cut.** These are kept and listed with their reason; they take the feed's line where the feed does not
  fold:
  - a spike that carries a stop call: a stop of a pattern on the shape projects onto the cut stretch within 70 m, the
    reach of `match_calls_hinted`;
  - a spike whose apex lies within 70 m of such a stop: a stub served mid-route;
  - a U-turn whose two legs lie on different ways that are each one-way for buses: the two carriageways of a dual
    carriageway, turning at a median opening. One-way is read from the graph, which holds such a way's edges in one
    direction only.
  The feed-shapes stage now reads `stop_times` and `stops` for this.
- **Gate.** An area or city build refuses any mid-route fold left after repair. The exception is a place recorded
  in the city configuration under `transit_match.fold_exceptions`, each entry with `shapes`, `at` (lon, lat),
  `reason`, `date` and `status`. Every run prints the exceptions it applies. An exception covers only the shapes it
  names, within 15 m or its own `radius_m`. It is added only after someone has looked at the place, never to make a
  build pass. An exception is part of the match key. At an exception the feed's line is taken even if it folds too,
  as long as it adds no fold.
- **Exceptions recorded:** none. Grigiškių žiedas (bus 28 a2-b2) was recorded as an exception on 2026-12-12 and
  became a derived spur turn on the spot the same night (below), so its hand entry was dropped: one mechanism. The
  evidence and the three crops, 5-bus-28.jpg among them, stay in
  transit-match-2026-12-12.
- **A circle with a stop that the feed does not make** takes the feed's line for that stretch. It is listed with
  the reason "circle with a stop, not in the feed", counted and printed on every run. It is refused only if the
  feed's line folds there.

### Feed stretches are the operator's line, not matched

- **Where a fold stays after the apex cut** and the feed does not fold there, the stretch takes the feed's line. The
  join is sought where the matched path runs within 3 m of the feed. If there is none, it is sought within 15 m: the
  operator's line is often offset from the OSM centre line by that much.
- **Listing.** Each stretch is listed in `feed_stretches` as `[from metre, to metre, largest distance from the
  matched centre line]`, so a carriageway-gate "shape" place can be traced to it.
- **Stop calls** on the stretch are matched to the shipped line again and stay in order.
- **What it is.** On these stretches the bundle shows the operator's line, which is what the public site draws
  everywhere today. It is no worse than production, but it is not matched, and the documents do not call it matched.

### Full circles

The first published match drove bus 122 b-a round a roundabout more than twice. Matched shapes had 52 full circles
in 20 places; the feed has 4. A circle is the path coming back within 2 m of a point with the same heading (within
30°) after 20–200 m of travel.

- **Cut.** A circle is cut where the path closes it.
- **Allowed.** Where the feed of the same shape circles at the same place (within 10 m on the feed, within 70 m of
  the matched circle; the feed is tested every 5 m, since its vertices are sparse), the circle stays. These are
  derived, not listed by hand, and the gate prints them on every
  run.
- **Refused.** A circle with a stop call on it is never cut. A terminus loop with a stop is real. If the feed does
  not circle there, it is listed and the build refuses it.
- **Report.** transit-match prints, by mode, the circles found, cut, allowed and refused, and every circle place.

### Owed turns, spur turns and the loop repair (2026-12-12)

The fifth city run was refused on 15 folds in 13 places (10 physical places). Crops and measurements are in
transit-match-2026-12-12. They are of three kinds, and each is
decided by rule, not by hand.

- **The matcher folds alone where the feed drives a loop (repaired).** At Deivių st. (bus 52), the turning loop
  north of Įtraukties centras (bus 122) and the yard road past Fabriko st. (bus 51), OSM gives the matcher no way
  round. It runs to the last node and turns back, and the feed's loop does not fold. The repair failed for two
  reasons:
  - It joined back onto the feed at the first vertex past the apex. The overshoot was already further along the
    feed, so it replaced about 6 m and the fold stayed.
  - On a street the feed runs out and back along, the way back was projected onto the feed's way out.

  Now the join after the turn is taken only once the turn is complete: the path is back on the feed's line and
  heads its way (within 30°) for 20 m. The join before the turn is chosen the same way, looking back. Each join
  uses the tightest reach that finds one (3 m, else 15 m), so a jog just past the turn is replaced and not joined
  onto. A point heading against the feed where it projects takes the first stretch ahead, within 1.5 km and 10 m of
  it, that runs its way: the feed's own way back.
- **A turn owed to a transit connector (`owed_turns`).** The feed turns at the same node as the matched fold, and
  the shape takes the feed's line, which no longer folds there. What is left is a sharp turn at a node, which the
  transit connector of [TRANSIT-JUNCTIONS](TRANSIT-JUNCTIONS.md) gives its radius. All of these must hold:
  1. the feed passes within 3 m of the apex, at the same point of the route;
  2. the feed turns there by at least 60° on chords 15 m either side, and the feed has no fold within 30 m;
  3. no stop call lies within 30 m of the apex;
  4. the replacement leaves no fold.

  Examples: an acute node across carriageways, an overshoot onto the far carriageway's node, a hook on the split arm
  of a roundabout, and a left turn out of a slip road.
- **A spur turn on the spot (`spur_turns`).** The feed goes on up a spur and turns on the spot itself, at a stop
  pole or the end of a street. Neither line is drivable. The operator's line says the vehicle goes to the end and
  comes back, so the shape takes the feed's line through its fold. The fold stays: the gate excuses it, the run
  prints it, and its known defect is "vehicle turns on the spot" with a turning loop owed. All of these must hold:
  1. the feed's own line folds (the fold test) further along the route, within `transit_match.spur_reach_m` of the
     matched apex (150 m in the Vilnius configuration);
  2. the matched apex lies within 5 m of the feed's line, at the same point of the route;
  3. between the apex and the feed's fold, the feed's way out and way back lie within `transit_match.spur_legs_m`
     of each other (7.5 m in the Vilnius configuration, Estimated: the two sides of one street; measured 6.0–7.1 m
     at Balsių mokykla, Kaimynų st. and Grigiškių žiedas; first set at 6 m before any measurement). That makes
     it a spur on one street, not a loop; a loop must be driven, and the loop repair takes it;
  4. the shape takes the feed's line through its fold and leaves no other fold.
- **Report.** Every run prints one line per place:
  - "turn owed to a transit connector at … : matched X deg, feed Y deg at Z m";
  - "spur turn on the spot at … : feed folds N m past the matched apex, at stop S, legs L m apart; turning loop
    owed". The leg distance is printed so its margin to the limit is visible on every run.

  The after-repair table counts both by mode. The shipped timetable lists them in `shapeEvidence.owed_turns` and
  `shapeEvidence.spur_turns`. The gate refuses every fold that is none of owed, spur, repaired or a recorded
  exception.

## Shipped geometry (2026-12-11)

The first matched timetable was 23.7 MB against 7.4 MB for the feed timetable. The tile session measured the low
profile's JS heap 20–30 MB higher. The shapes made the difference: 3.4 → 19.7 MB, from 126 k to 637 k vertices (the
matched line follows every OSM node and the 20 m samples), and 7 decimals instead of the feed's 5.

When the timetable is written, each matched shape is simplified (`ship_shape`).
- **Simplification.** Douglas-Peucker within 0.7 m, coordinates rounded to 5 decimals (the feed's precision: 1.1 m
  north-south, 0.64 m east-west), metres measured again along the result. The stop calls are then matched to the
  shipped line.
- **No added turns.** Where simplification or rounding would add a reversal or a retrace that the matched line does
  not have, every matched vertex within 40 m is kept at 6 decimals. Two cases cause it: a tight turning loop
  shortened into a polygon, and a short step back turned round by rounding.
- **Evidence.** `shapeEvidence` records the tolerance, the digits and `shipped`: points before and after, windows
  kept fine, and borderline detections left (a roundabout near the 150°-in-30 m threshold, with the line within
  0.1 m of the matched one).
- **Measured on the first published match.**
  - Points: 636,960 → 122,147, against 126,434 in the feed timetable.
  - Shapes: 19.7 → 3.29 MB, against 3.41 MB in the feed.
  - Deviation from the matched line: p95 1.13 m, max 1.17 m. That is below half a vehicle width (1.275 m), the
    margin at which the carriageway gate counts a body place. The game also re-centres the path on lane anchors 12 m
    apart and smooths it over ±4 m.
  - 444 windows were kept fine; 14 borderline detections remain, all on roundabouts.
- **Tolerances tried.**

  | Tolerance | Decimals | Points | Shapes | Turns added |
  |---|---|---|---|---|
  | 0.3 m | 6 | 162 k | 4.7 MB | 3 |
  | 0.3 m | 5 | 162 k | 4.4 MB | 36 |
  | 0.5 m | 5 | 138 k | 3.7 MB | 38 |
  | 1.0 m | 5 | 102 k | 2.7 MB | 18 |

  "Turns added" is before the guard. 0.7 m is the largest tolerance whose error stays under the gate's margin.
- **6 decimals (2026-12-12, for the next rebuild).** At 5 decimals the 1.1 m grid, not the simplification, made
  most of the 1.17 m maximum, 0.1 m under the gate's margin. At 0.7 m and 6 decimals: 122,095 points, shapes 3.55 MB,
  timetable 7.61 MB (1.47 MB gzip; 5 decimals: 7.36 MB, 1.40 MB gzip), deviation p95 0.72 m, max 0.73 m, 398 guard
  windows, no borderline detection left. The heap is the same, since the game holds doubles either way. The guard
  windows come from the simplification, not the rounding: Douglas-Peucker alone, before any rounding, adds 396
  reversals by shortening tight 180° turns (loops, roundabouts) into less than 30 m of path. The windows put those
  vertices back and cost few points.
- **Not done.** 113 of the 706 shapes repeat another shape's geometry, in the feed timetable too; sharing them needs
  a format change in the game.
- `./city bundle` prints the timetable's size and points beside the previous bundle's.

## How area builds find the match

`./city transit-match <city> --mode all` publishes its result in the stage registry (`<stage cache>/published/
transit-match/<key>.json.gz`). The result is JSON, not a pickle, so reading it runs no code, and it is not pruned. The
key is a hash of:
- the OSM extract's sha256;
- the feed's sha256;
- the configured open ways;
- this module's code and rules.

An area that names its city (`"transit_match_city": "vilnius.json"`) has its stages find the match by computing the
same key from the extract and feed it uses: `trolley-wires`, and `transit-sweep` when `transit_sweep` is set. No path
appears in any configuration. A missing or stale match (another feed edition, another extract) fails the build
with the command to run. Explicit paths (`matched_shapes`) remain only for one-off runs and tests. `pilot` and
`west` name their city since 2026-12-11.

Transit-match and transit-sweep land together, with the transit carriageway gate's baseline restated in the same
change and the "undrawn" places in their own column.

## Cost

Before the first run I estimated 15–30 min for the whole feed. The measured cold run is 78 s, with the graph read
taking 33 s of it. Routes are cached per start state, so shared corridors are routed once. The stage cache makes the
next run a hit until the feed, the extract, the configuration or the code changes. Area builds and the game pay
nothing: the matched geometry replaces the feed geometry in the same file.

## Still to do

- The traffic session's gate on the all-shapes variant (bus counts).
- The wire continuity check on `pilot` and `west`, with `loose_m: 0` and the matched shapes, in the held area builds.
