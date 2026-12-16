# Signal supports

Rule accepted by the review on 2026-12-11 after Viktoryia's finding that junctions show too many signal poles,
some badly placed. Code: `harness/signal_supports.py`, area stage `signal-supports` (`harness/area_pipeline.py`).

## What the build had

- The municipal inventory (`Šviesoforai`, layer 4) gives 6,023 current signal heads in the city atlas. Each names
  its support (`Atramos_GUID`, kept as `support`): 2,717 supports. 1,077 carry one head, 707 two, 541 three and
  392 four or more (up to 13).
- The renderer draws one bare pole per head. City-wide that made 6,054 poles and 286 junctions where a pole had
  more than four others within 10 m; 28 % of the heads stand more than 0.3 m inside the modelled carriageway
  (part of them really hang over lanes, part is the modelled width).
- OSM signal nodes add an estimated head only where no surveyed head lies within 35 m: 31 in the city, none
  doubling a surveyed head.

## Sources

The same municipal service publishes the supports and their arms. Metadata read on 2026-12-11 at 14:12 UTC
(`MapServer?f=json`, `MapServer/0?f=json`, `MapServer/15?f=json`); no records were downloaded then.

| Layer | Content used |
|---|---|
| 0 `Atramos (t)`, points | position; height class `aukstis` (1.35, 4, 6, 8 m, other); arm length class `ilgis` (1.5 to 6.5 m); colour `spalva` (galvanised, RAL 9004 matt); type `tipas` (ordinary, push-button post, VVT, VA); status fields; `GUID`, `GlobalID`, `Atramos_l_GUID` |
| 15 `Atramos (l)`, lines | the arm as drawn: cantilever or lattice (`tipas`), length class, the support it belongs to (`Atramos_t_GUID`) |

Terms: the service and both layers carry no description, copyright or licence text; the redistribution licence is
unspecified, as for the signal heads (docs/PUBLIC-DATA-TERMS.md). The query reads only the fields above; the layers
also hold editor names, which are not requested. Records use the inventory's own state rule: approved new or
existing, not rejected, not dismantled.

## Tiers

The supports layers are a local-tier adapter: they state no licence, so the rule must work without them. Without
the layers (or when the service is unavailable) every support is derived from its heads; that path needs only the
heads, the streets and the crossings. Every product of the two layers (surveyed foot, height class, colour, arm)
carries `releaseReview` and the source entry is marked `tier: local`, `release_review: true`, as for the lidar.

## Rule

1. **One support per `Atramos_GUID`**, a `signalSupport` point carrying its heads. Heads stay Observed at their
   surveyed positions and gain `supportId`, `mount` (`shaft` or `arm`) and, on the shaft, `stackIndex` within
   their bearing group (20°).
2. **Position.** Where the supports layer has the support, its surveyed point is the foot (Observed), with the
   height class and colour; a surveyed foot inside the modelled carriageway is kept and flagged
   (`footInCarriageway_m`). Otherwise the foot is Derived: the head farthest outside the carriageway; if every
   head is inside, the nearest head moved to the kerb plus 0.5 m. A derived foot never stands on a carriageway, on
   a mapped crossing or within 0.5 m of one (it slides up to 3 m; a remaining conflict is flagged `footProblem`).
3. **Arms.** The arm from layer 15 where it exists (Observed). Otherwise a cantilever (Derived; length from the
   support's length class when surveyed) when a head is more than 1.5 m from the foot or over the carriageway;
   such heads hang from it.
4. **Heights.** The surveyed class; else 6 m with an arm, 3.9 m with a vehicle head, 2.45 m otherwise (Estimated).
5. **Duplicates.** The 35 m rule stays in the placement step; the report counts OSM-estimated heads within 35 m of
   a surveyed head (expected 0).
6. **Report per area** (`metrics.geography.signalSupports`): heads, supports, surveyed and derived supports, feet
   moved, observed and derived arms, crowded junctions (a support with more than four others within 10 m,
   junctions joined at 30 m), supports on a carriageway, supports on a crossing, duplicate OSM heads, and the
   inventory's availability and record counts; where the layer is read, the number of surveyed feet more than
   2 m from the foot the derived rule would give, with the median and 90th percentile of that distance (what a
   city without the layer loses). Each surveyed support carries its `derivedFootOffset_m`.

## Dry run on the existing scenes (2026-12-11, not a build; supports layer not yet read)

| | pilot | west |
|---|---|---|
| Heads | 615 | 9 |
| Supports (all derived) | 271 | 5 |
| Feet moved off the carriageway or a crossing | 57 | 2 |
| Derived arms | 169 | 3 |
| Crowded junctions; supports on a carriageway; on a crossing; duplicate OSM heads | 0; 0; 0; 0 | 0; 0; 0; 0 |

## Still to do

- Area builds of `pilot` and `west`, which read the two support layers for the first time; check the join of
  `Atramos_GUID` to the support identifiers and how many derived feet and arms the surveyed ones replace.
- Renderer (tile session): draw supports, not heads (`signalSupport`, the head `supportId`, `mount`, `stackIndex`,
  `armEnd`, `height_m`, `colour`).
