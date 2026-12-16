# Airfield surfaces

Status, December 16, 2026: Vilnius Airport (runway 01/19, its taxiways and the apron) is drawn from OSM in the six detailed windows that cover it. The terminal pass is separate (`airport_departures` in `harness/landmark_vilnius_batch27.py`).

## Method

`harness/airfield.py` turns OSM aeroway features into land-cover parcels for any area whose configuration has an `airfield` block. The land-cover stage (`harness/land_cover.py`) adds them ahead of every other mapped surface:

| Feature | Geometry | Surface |
|---|---|---|
| `aeroway=runway` | centre line buffered by its mapped `width`, flat ends | `surface`, else asphalt |
| `aeroway=taxiway` | centre line buffered by `width`, else `taxiway_width_m` (Estimated), round joins | `surface`, else asphalt |
| `aeroway=apron` (way or multipolygon) | the mapped area; a relation with members outside the area's extract is fetched whole and cached like land-cover relations | `surface`, else `apron_cover` (Estimated); it takes precedence over taxilanes mapped across it |
| markings (`markings: true`) | on runways: a dashed centre line (30 m dashes, 20 m gaps, 0.9 m), side stripes and threshold bars; on taxiways: a 0.6 m yellow centre line (ICAO Annex 14 pattern on the mapped centre line, Derived) | `marking`, `marking_yellow` |

The game bakes land cover into the leaf ground raster (`game/src/land-cover.js`), so the pavement follows the terrain, keeps its edges, adds no geometry or draw calls, and shows no seams or raised strips. HLOD parents merge the same parcels at their own texel density, so the edges stay crisp in the overview (`game/src/hlod.js parentInfo`). No traffic, routing or flight logic is involved.

## Configuration

```json
"airfield": {"taxiway_width_m": 18, "runway_width_m": 45, "apron_cover": "concrete", "markings": true, "note": "…sources…"}
```

Put the block into every window that covers the airfield, so overlapping windows agree. Another city needs only its OSM aeroway mapping and this block; widths and the apron surface are recorded as Estimated where OSM does not map them.

## Vilnius

Runway 01/19 is mapped 2,515 m × 50 m, asphalt (OSM way 4871126); taxiway widths are not mapped (18 m, Estimated); the apron is OSM relation 3536241 without a surface tag (concrete, Estimated). Windows: `naujininkai-vikingu`, `liepkalnis-south`, `naujininkai-radviliskio`, `salininkai-gardens`, `naujininkai-rodunios-sodu-6-oji`, `airport-terminal`. The dark lines across the apron are airside service roads mapped in OSM and drawn by the street renderer, as before. Review: `docs/evidence/claude-airport-2026-12-16/REPORT.md`.
