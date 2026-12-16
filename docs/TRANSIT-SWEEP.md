# Swept path of buses and trolleybuses

Item C of the review on 2026-12-11 (accepted; code and unit tests; not yet in an area build). Code:
`harness/transit_sweep.py`, area stage `transit-sweep`. It runs on the matched way sequences of
[transit-match](TRANSIT-MATCH.md) and lands together with it: on their own the matched shapes hold the road centreline at
turns, and the transit carriageway gate then finds bodies sweeping past the kerb at three places.

## Why

The traffic session's gate counts transit bodies outside the drawn carriageway. After matching (trolleybus shapes)
the trolleybus places inside lane coverage went from 37 to 23. Of the 23, 19 are cause "body", the bodies sweeping
wider than the drawn road, and 6 of those are new because the matched line follows the centreline at turns. Three
are over 3 m:

| Place | Position | Gap |
|---|---|---|
| Kalvarijų g. | 25.28058, 54.69292 | 5.21 m |
| J. Basanavičiaus g. | 25.27779, 54.67992 | 3.71 m |
| A. Goštauto g. | 25.27176, 54.69220 | 3.45 m |

## Model

`envelope(radius, body)` gives the swept annulus when the front axle centre runs on a circle:
- the inner edge is the innermost wheel path: the rear axle, or the trailer axle for the articulated body (through its hitch);
- the outer edge is the front corner (wheelbase plus front overhang).

Bodies, in `transit_sweep.BODIES`, are estimates for common European city vehicles:

| Body | Width | Wheelbase | Front overhang | Hitch | Trailer |
|---|---|---|---|---|---|
| 12 m rigid | 2.55 m | 5.9 m | 2.7 m | – | – |
| 18 m articulated | 2.55 m | 5.3 m | 2.7 m | 1.6 m behind the front unit's rear axle | 6.3 m |

Against the EU turning annulus (outer 12.5 m, inner 5.3 m), with the outer corner on 12.5 m, the model's inner edge is:
- rigid: 6.5 m;
- articulated: 4.4 m, about a metre inside the annulus, so conservative.

Swept width at front-axle radii (m):

| Radius | 10 | 12 | 15 | 20 | 30 | 50 |
|---|---|---|---|---|---|---|
| 12 m rigid | 5.90 | 5.37 | 4.83 | 4.29 | 3.73 | 3.27 |
| 18 m articulated | 7.99 | 6.86 | 5.91 | 5.04 | 4.21 | 3.55 |

## Rule

1. **Ways.** A way that a matched transit route uses, with a tightest radius under 150 m (chords probed ±10 m), is widened to the
   swept width of the widest body plus 0.5 m clearance. Other lanes keep 3 m each.
   - This happens only where the mapped width is an estimate: `widthStatus` becomes `swept`, `widthBeforeSweep` keeps
     the old value, and `widthEvidence` names the body and the radius.
   - An observed width is kept; the shortfall is recorded as `sweptWidthShort_m`.
2. **Turns.** At each junction node (degree 3 or more over the carriageways) where a matched route turns by 20° or
   more, the stage adds a `transitTurn` point with:
   - `mappedRadius_m`: the radius of the mapped corner;
   - `turnRadius_m`: the radius the body uses, no tighter than its built-for circle (9.9 m at the front axle for the
     articulated body);
   - `innerRadius_m`, `outerRadius_m` and `sweptWidth_m` of the annulus;
   - `turnCentre`: the circle tangent to both arms, on the inner bisector;
   - the turn angle and the number of shapes.
   The street renderer (tile session) draws the kerb fillet from these: pave the annulus sector between the two arms.

## Ground it takes

Widening and fillets take ground from something. The stage checks each widened strip (the new carriageway outside
the mapped one) and each turn sector (the annulus between the two arms):

- **Building footprints** are never cut. A widening or a sector that would overlap a building by more than 0.5 m²
  is not made: the way keeps its width (`sweepUnresolved`, `sweptWidthShort_m`), the turn keeps its mapped corner
  (`resolved: false`, `buildingOverlap_m2`, no sector polygon), and the place is listed in `unresolved` with its
  position. In the Old Town a 9.9 m turn radius where the map has 5.5–7 m is real ground; such a corner stays as
  mapped and is reported.
- **Pavements, crossings, stop platforms and cycle paths** under the new ground are reported as square metres per
  kind (`taken.ways`, `taken.turns`).
- **Signal heads** inside the new ground are listed (`heads_inside`).

A resolved turn also gets a `transitSweep` polygon, the paved sector. Its ring is closed and keeps the arcs' own samples: 17 points on the outer arc, then 17 on the inner arc reversed. The polygon carries `turnCentre`, `innerRadius_m` and `outerRadius_m` itself, because a tile may hold the sector without its `transitTurn` point. The later stages treat the sector as carriageway:
- `signal-supports` moves a derived foot out of a sector, and reports a surveyed foot inside one with
  `footInCarriageway_m`;
- `wire-spans` keeps poles off a sector, and counts lamp columns that stand inside one.

## Stage order

`transit-match` (city) → `transit-sweep` → `signal-supports` and `wire-spans` → the rest. The area pipeline runs
`trolley-wires`, `transit-sweep`, `signal-supports`, `terrain-crossings` and so on, with `wire-spans` after
`lighting`. The supports and spans therefore see the widened ways and the sectors.

## Dry run on existing scenes (2026-12-11, not a build)

In memory, on the integration bundle's `detail-pilot` and `detail-old-town` scenes, with all 706 matched shapes:

| Scene | Ways used | Widened | Junction turns |
|---|---|---|---|
| pilot | 157 | 16 (1.8 km) | 24 |
| old-town | 16 | 2 (0.26 km) | 2 |

The places from the gate:

| Place | Turn found | Corner | Mapped radius | Turn radius | Swept |
|---|---|---|---|---|---|
| Kalvarijų g. | 7 m away | 92° | 5.5 m | 9.9 m | 8.1 m |
| A. Goštauto g. | 8 m away | 90° | 7.1 m | 9.9 m | 8.1 m |
| J. Basanavičiaus g. | 4 m away | 121° | 5.7 m | 9.9 m | 8.1 m |

The 8.1 m is between 4.4 and 12.5 m from the turn centre.

At the A. Goštauto link at the Green Bridge south end (her picture), matching alone takes the place from 3.54 m
to 0. There is a 40° turn on a 14.5 m radius (swept 6.0 m), and the link is widened from 9.6 to 11.5 m. The new 3.45 m
place on the same street (25.27176, 54.69220) is a turn that only the fillet closes, so the street is not done before
C lands.

## Configuration

`transit_sweep: {}` together with `transit_match_city` enables the stage; the matched shapes come from the stage
registry (docs/TRANSIT-MATCH.md, "How area builds find the match"). An explicit `matched_shapes` path is for
one-off runs and tests. Bodies and
thresholds can be overridden in the same object. The trolleybus wire stage reads matched shapes the same way
(`trolley_wires.matched_shapes`). Both refuse a file made from another edition of the feed.
