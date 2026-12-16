# Trolleybus wires

Rule accepted by the review on 2026-12-11 after Viktoryia's finding on the combined build: on the Green Bridge the
wires were drawn, on the streets around it they could not be seen, and nothing held them. Code:
`harness/trolley_wires.py`, area stages `trolley-wires` and `wire-spans` (`harness/area_pipeline.py`).

## What the build had

- Ways carry `trolleyWire` from the OpenStreetMap tag `trolley_wire` only. In Vilnius the tag covers the network:
  99.0 % of the 131.7 km of trolleybus route shapes in the timetable feed lie within 12 m of a tagged way, and
  98 % (81.7 of 83.4 km) inside the detailed tiles. The street renderer emits wire geometry for every tagged way
  (`game/src/street-space.js`, the same code for streets and bridge decks).
- The wire is a flat ribbon 5.4 cm wide, 5.6 m above the road: about 0.3 CSS pixels at 150 m from the gameplay camera,
  and dropped by level-1 HLOD parents. A two-way street without transit lanes gets one pair over its centre line.
  Nothing holds it. These are renderer matters (tile session).

## Rule

1. **Evidence per way.** Observed: the OSM tag (`trolleyWireTag` keeps its value: yes, forward, backward).
   Derived: a trolleybus shape of the timetable feed runs along the way within `match_m` (6 m) over at least
   `share` (80 %) of its length, in the way's direction (`forward`) or against it (`backward`). Every trip of the
   feed counts; wires do not depend on the service day. Driveways, parking aisles and other private service ways
   never carry wires. A city without the tag gets its wires from the feed alone.
2. **Directions.** `trolleyWireDirections` lists the served directions: from the tag (`yes` follows the motor
   directions), from the feed, or both. Where tag and feed disagree, `trolleyWireDirectionNote` records both. One
   pair of wires hangs over the right-hand lane of each served direction.
3. **Continuity**, per route shape inside the area (30 m in from its edge), sampled every 5 m: a sample is wired
   when a wired way of the shape's direction lies within 8 m. Tolerated: gaps up to 15 m, gaps up to 40 m within
   25 m of a junction node, and gaps where wires of the shape's direction lie within 25 m (a feed shape that cuts a
   bend with a straight chord; counted as `shape_off_street`). A shape passes with at least 99 % wired or
   tolerated and no other gap. The record lists each shape with its routes, wired share and the gaps with their
   positions. `gate: "report"` records; `gate: "fail"` stops the build.
4. **Spans, rule v2 (2026-12-11).** Under rule v1 there were 17 standalone poles within 60 m of her Green Bridge
   corner: one span per way, restarting on every junction piece, four poles across a dual carriageway, and lamps
   found only within 6 m. Rule v2:
   - **Runs.** Wired ways are joined into runs where one continues another through a node that no other wired way
     touches, at less than about 30°. Spans go every 35 m or less along the whole run.
   - **Columns first.** Before adding poles, a span moves up to 15 m along the run to a column within 3 m beyond
     either kerb. A column is a lamp column (pendant, bowl, twin lantern, support or globe cluster, 6.5 m or taller,
     not at a building), or a signal support with a surveyed height class of 6 m or more. In central Vilnius the
     lighting columns are largely the contact-network poles themselves.
   - **Dual carriageways.** Where a parallel wired carriageway lies within 20 m on one side, the span reaches its
     far kerb, and that carriageway gets no span of its own there. The span has poles at the outer kerbs, none in
     the median.
   - **Open corners and nearby columns (2026-12-11, review decision).** Where no facade stands within rosette range
     on that side, a column may stand up to 9 m beyond the kerb (`open_corner_reach_m`); elsewhere 3 m, so path
     lights by houses never carry a span. A pole that would stand within 5 m of such a column on its side is that
     column (`beside_column_m`), unless the span would then skew past the cap. Estimated, from an orthophoto reading
     of pole shadows at one junction (mounting evidence).
     The 9 m is a stopgap, named as one: it exists because junction carriageways are modelled as centre lines with
     nominal half widths, so at junctions the modelled kerb lies inside the real one (her Green Bridge junction:
     flared corners, a slip lane and the triangular island outside the modelled edges). A span ending on a surveyed
     tall column becomes right by itself once the junction surface is right; where a junction carriageway area
     exists the reach returns to 3 m against the real kerb. A street-level check of the three junctions is still
     open.
   - **No wire through a building.** A span end whose wire would cross a building footprint ends at the facade it
     meets, as a rosette.
   - **Junction pieces.** A run shorter than 25 m with an end within 20 m of a junction node gets no span of its
     own; the approaches' spans hold it.
   - **Ends.** Each end, following the [mounting evidence procedure](STREET-LIGHTING.md#mounting-evidence-at-structures):
     - the column found, within 6 m along: Observed position, shared;
     - a facade rosette where above-ground facades stand within 12 m of both kerbs: Estimated, 6.5 m;
     - on a bridge deck without a column: unresolved (no freestanding support on a deck);
     - otherwise a freestanding pole 0.5 m outside the kerb, moved up to 3 m along the run off a crossing, a
       footprint or a turn sector; unresolved where neither works.
   - **Report.** It counts spans moved to a column, spans merged, spans across a dual carriageway and junction
     pieces without a span. Unresolved ends are listed by reason.

   In memory, on the pilot and west scenes built at 014ec11:

   | | Pilot, v1 | Pilot, v2 | West, v1 | West, v2 |
   |---|---|---|---|---|
   | Spans | 262 | 163 | 97 | 52 |
   | Standalone poles | 391 | 168 | 184 | 69 |
   | On lamp columns | 69 | 130 | 4 | 32 |
   | Standalone poles within 60 m of her corner | 17 | 11 | | |
5. **For the game sessions, not the harness:** a wire needs a minimum screen width, or a line primitive, so continuity
   reads from the gameplay camera. Acceptance is reviewed from that camera along every route in the detailed districts.

## Configuration

A city or area enables the stages with a `trolley_wires` object (rules override the defaults in
`trolley_wires.DEFAULTS`) and needs `live_transit_inventory` for the feed. Enabled on 2026-12-11 for `pilot`
(the centre, 13 routes, Green Bridge) and `west` (6 routes), with `gate: "report"`. The detailed districts of the
atlas follow once both builds are reviewed; their configs do not name the transit inventory yet.

## Dry run on the existing scenes (2026-12-11, not a build)

The functions ran in memory on the integration bundle's `detail-pilot` and `detail-west` scenes (built before
this change; the tag value was taken as `yes`) with the cached feed (113 trolleybus shapes).

| | pilot | west |
|---|---|---|
| Ways Observed only / Observed and Derived / Derived only | 17 / 94 / 0 | 10 / 19 / 1 |
| Metres Observed only / Observed and Derived / Derived only | 1,121 / 6,191 / 0 | 500 / 2,313 / 21 |
| Route shapes checked, failing | 63, 0 | 8, 0 |
| Spans | 262 | 97 |
| Ends: lamp column / facade rosette / pole | 68 / 52 / 397 | 4 / 0 / 184 |
| Unresolved: deck / crossing or footprint | 6 / 1 | 6 / 0 |

Before the chord tolerance, 48 of the 63 pilot shapes failed. The gaps were all where a sparse feed shape cuts a bend of
a wired street, for example Žygimantų g. at 54.6886 N 25.2868 E (29 shapes, 20–35 m) and Kalvarijų g. north of the
Green Bridge (routes 6 and 9, up to 195 m with the street 10–20 m from the chord).

## Still to do

- Area builds of `pilot` and `west` through the stages, the record checked, then the browser review from the
  gameplay camera along every route (acceptance: continuity, and spans that read as holding the wires).
- Renderer (tile session): a minimum screen width for wires, one pair per served direction from
  `trolleyWireDirections`, spans and poles from `wireSpan` and `wirePole`, wires kept in level-1 parents.
- The atlas streets layer (`streets-*.json`) still carries the tag only.
