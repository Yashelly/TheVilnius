# Vilnius Old Town

## Observatory and southern churches, 13 December 2026

The municipal review keeps the Observatory in the Old Town streetscape. Look for its four-faced clock above the east corner of the observation range. The clock marks the building and does not display simulation time. Record the eave and the top of the finial separately. In Central Blocks, compare the light peach tower of All Saints with the paired square towers at Orthodox Holy Spirit. The small front roofs are pyramids. The crossing behind them retains a dome. The Dominican church with the same dedication is a different building.

## B1 · Landmark and roof review · 13 December 2026

Start at Town Hall Square and follow the paired red caps to St Casimir. From Vilniaus Street look for the pale belfries and the lower domed chapel of St Catherine. The high, separate St Johns belfry marks the Great Courtyard. The Observatory projects into a second court further west. St Nicholas has a stepped red front. South of the square, use the offset tower of All Saints and the high crossing dome behind the entrance to Orthodox Holy Spirit. The Academy anchors the western end of the pilot scene along Gedimino Avenue.

Review, photo credits and budgets · Frame boundaries and ownership · Discovery and business proposals

### Rebuild from existing sources

Use a private cache and the read-only municipal source root. The latter must contain the referenced source receipts. Existing external links are allowed when their targets lie under that root. Derived data stays private. No custom reader is required.

```sh
SRC="$HOME/Library/Application Support/Vilnius Tycoon/sources"
DST="$HOME/Library/Caches/vilnius-tycoon-codex/sources"
B="$B1_WORK/finish"
export CITY_SOURCE_ROOTS="$SRC"
for area in old-town central-blocks pilot; do
  cache="$DST"
  if test "$area" = pilot; then cache="$B/pilot-source"; fi
  nice ./city build "$area" --offline --source-root "$SRC" --cache "$cache" --stage-cache "$B/stages" --tiles --strict-tile-budget
  nice ./city export-tiles "$area" --origin city --cache "$cache" --strict-tile-budget --out "$B/$area-grid"
done
nice ./city preview old-town --port 8930
```

Set `B1_WORK` to a private workspace before running. Pilot used a separate initially empty source cache. Its feed and extract came from the same root. The matching published stage was linked read-only into the private stage registry at `stages/published/transit-match/c74ea134d72636e36cecbd915b4a0dd8.json.gz` under `$B`. For another feed or extract use the corresponding verified stage, or run `./city transit-match vilnius --offline --mode all` with the same private cache and stage arguments first.

Use the tiled scene in the preview, the game camera at noon and the low profile. The camera records provide longitude, latitude, distance in metres, polar angle, azimuth and target height above ground in that order after each name. Check buildings with the surrounding roofs first. Toggle buildings off for the square, the Gate of Dawn approach and Green Bridge. The background outside each standalone area is empty and the ground uses the plain fallback.

### Ownership and detail

Keep the six northern hosts in Old Town, All Saints and Orthodox Holy Spirit in Central Blocks, and the existing GRPK Academy shell in Pilot. Reuse the OSM and GRPK IDs in the report. A landmark inside a larger overlapping window is modeled only in its owner. Leave the municipal profiles unchanged. On future edits match the nave axis to the elevation ridge. All Saints uses the short axis of its enclosing rectangle. Its courtyard wings need a clipped roof before replacing the flat approximation. Measure each change in the three isolated grid exports and recheck ownership before integration.
