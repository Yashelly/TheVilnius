# Recognisable shops

Status, December 15, 2026: stage A, four pilots (Codex RETAIL.md). IKEA Vilnius, Lidl Rasų g. 9A and Maxima XXX Ukmergės g. 282 are store models; Maxima X at Gedimino pr. 18 is a ground-floor sign on a host whose historic facade stays. Reuse across the city (stage B) waits for review. Hotels are not retail: Codex owns hotel architecture and signs, and the generic sign generator skips all lodging.

## What a store is made of

| Layer | File | Holds |
|---|---|---|
| Profile | [configs/vilnius-retail.json](../configs/vilnius-retail.json) | `chains`: colours, sign arrangements and formats (Maxima X, XX, XXX, XXXX) read from dated exteriors, with references and status; `sites`: per store the host, area, anchors on the outline, measured or estimated dimensions and the evidence line; `signs`: verified ground-floor signs on hosts that keep their own facade |
| Compiler | `harness/retail.py` | resolves `@name` values from the chain and its format, writes the sites' architecture file; `retail_signs` hands the signs to business_signs |
| Store models | [configs/vilnius-retail-architecture.json](../configs/vilnius-retail-architecture.json) (written, do not edit) | one `retail_store` model per site, imported by the area that holds the host (`architecture_imports`) |
| Recipe | `harness/landmark_retail.py` | generic `retail_store`: body with a flat or plane roof, parapet and roof panels; raised volumes; fronts with glazing, doors, bands, canopies, plates, lettering in coloured runs, roundels and sign boxes; pylons |
| Signs | `harness/business_signs.py` | an area's `business_signs.retail_file` and `verified_only` |

A value written `@blue` takes the chain's colour or format value, so a chain's look lives in one place and a site records only its exceptions. Marks are built from shapes and the game's block lettering (a square, a disc, a ring, coloured letter runs); no logo file or photograph is stored, fetched or drawn. Nothing reaches imagery or GIS services at build or run time.

```sh
python -m harness.retail configs/vilnius-retail.json           # after editing the profile
python -m harness.retail configs/vilnius-retail.json --check   # the test suite checks the written file too
./city build rasos-north --offline
```

## Rules

- **Only verified elements.** A site lists what a dated exterior, the orthophoto or the LiDAR shows; anything else is left out or recorded as Estimated or Synthetic in its evidence line. Letters are never enlarged to make up for a wrong building.
- **Heights.** The municipal LAS (2019) where it covers the site, recorded as Observed in the area's `building_overrides`; otherwise a photograph scale, recorded as Estimated.
- **Formats.** The Maxima board carries as many X as the store's format. A mall tenant gets a sign at its own entrance only, never the mall's whole facade.
- **Ground-floor shops.** A shop inside another building keeps the host's facade. Its sign stands on the ground-floor strip of the frontage nearest the recorded point, never between upper windows (`signs`, tier 2).
- **Hotels.** Excluded from the sign generator (`lodging_excluded` in the metrics).
- **Off by default.** The generic sign pilot draws only verified retail signs where an area sets `verified_only`; elsewhere an area draws no signs unless it asks for them.
- **Distance.** Store models are architecture: the HLOD parents drop parts below their drop size, so letters and fittings fall away with distance while the body stays. Sign meshes are leaf-only and leave with their leaf.

## Pilot review

Stage A report.
