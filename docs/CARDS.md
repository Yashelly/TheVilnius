# Discovery cards

The cards are a citywide pass. A district build only contributes scene geometry and facts. Keep the text, stop themes and reference landmarks in the city's cards profile. The offline viewer never calls a GIS service or an editorial API.

## Build and review

Run these commands from the repository root with the usual external source cache. The normal Vilnius facts build includes the pass and writes the scene pointer as before. Use a working scene when running it.

```sh
./city facts vilnius
./city facts vilnius --check
npm --prefix game run build
./city preview generated/vilnius-tiles
```

For copy edits, use an existing matching scene and facts directory. These commands produce and verify a separate bundle without modifying the input, the scene pointer or the published files. The check recomputes from local inputs, validates file checksums and compares the report and manifest. To preview that folder, append `&facts=/generated/vilnius-cards/manifest.json` to the scene URL printed by the preview.

```sh
./city cards vilnius
./city cards vilnius --check
node game/scripts/check-cards.mjs generated/vilnius-tiles generated/vilnius-cards
```

Use `--builds` for a different scene root, `--facts` for the input directory, `--out` for a dedicated cards directory and `--cache` for the verified external cache. Start with the unmodified build manifest, before staging or packing rewrites its paths. Apply editorial updates to the ordinary facts build before packaging. The original filenames, manifest hashing and packer carry both extensions. To repeat with fewer adapters, build West and run the same cards commands with area `west`, scene folder `west` and output folder `west-cards`.

## Card flights and street names

Keep the story readable without touching the camera. Only a separate **Fly to** button moves the camera. Each button carries the local destination name. On building cards the range uses the mapped distance where available, otherwise a straight line from the selected point. It is independent of the camera zoom and the length of a bus trip. A number inside a comparison may measure the distance between its two destinations.

For a clue that depends on a name, add its exact mapped spelling to `glosses` in the city's cards profile. Use a short English reading, including the feature type, such as `"Rudens g.": "Autumn Street"`. The address, title and flight captions keep the Lithuanian text. Glosses are editorial translations. Do not infer naming history from them. Match the entire street name before a house number. Leave names without a reliable reading alone. The shared vocabulary is included once in the offline city file. A comparison carries `compareName` alongside its existing coordinates. A story may carry the destination name after the coordinate pair. Previous bundles without a label still have a generic flight button.

The named **Back** control keeps the last twelve origins in memory for the current page. Each record holds the camera pose, selected ID, tile key, hit point and card state. Returning resolves the feature again in the loaded scene. A departed vehicle may leave only the original view. Tapping the map during a flight cancels the movement without selecting whatever passed underneath.

Run the walk check with a matching scene and cards bundle after changing flight controls or destination data.

## Writing and choosing a story

A player should learn something at the pin, notice something nearby and have a reason to move on. Keep one to three short lines. Prefer a surprising use, a visible clue or a relationship with a second place. Do not invent a third line. Keep the address, timing, route actions, qualifications and sources accessible. Never turn a transit stop name into a claim about a walking entrance or a scheduled departure into live tracking.

1. Find a host ID in the joined facts. Check the actual clicked building in the game. Add its entry under `stories` in the profile referenced by `configs/<area>-facts.json`. Every line is an array of label, original English copy, source key and optionally a scene landmark ID. Label limit 9 characters, copy limit 80. The source needs a title, HTTPS URL, date checked and terms. Label legends explicitly. The harness rejects missing hosts, broken targets, missing attribution and duplicate copy. A thread starting with Nearby can follow a recorded building fact.
2. Keep the local stop names in `destinations` exact. Adding a meaningful pair to one theme lets the card connect two parks or two campuses on a specific trip. A vehicle counts distinct districts of stops, not districts crossed without stopping. Unknown polygons suppress that total. The next stop can be selected locally. A linked distant point moves the camera to the stop or mapped site. The service-day timetable remains the authority. The card for a stop uses its matched platform ID before the fallback proximity search.
3. For ordinary buildings, check use and context first. The harness uses mapped viewpoints, named cultural sites, district membership, street namesakes, verified floor comparisons for housing, and one-seat rides. It measures straight lines from a footprint centre to a mapped point. Ordinary place suggestions must be 60–1,250 m away. A suggested direct ride must serve the nearby platform (within 450 m) before its destination on the same scheduled trip. Read the service day in More. Verify street membership before mentioning another district or the only address on a street.
4. To add a skyline comparison put a landmark ID in `levels`. Compare terrain at the footprint centre and at the landmark point at least 2.5 km away. The difference must be at most 3 m. Local changes of at least 15 m are rounded to 5 m. Use ground levels only. Never infer a sight line, building height or accessible route. The model samples scene terrain triangles in longitude and latitude. Distances use the scene's local equirectangular frame, district membership uses the checksummed WGS84 municipal polygons. The facts sources file records the source dates, licences and uncertainties. The local terrain and named points inherit the scene's provenance.
5. Inspect ordinary houses on the same street, a landmark and its destination, two platforms of a stop, a trip entering a district and a night trip. Check More, citations and navigation at phone width. Read the low-variety queue before adding content. Review the roof silhouette and surrounding block from normal play. The visual review remains essential even when all IDs resolve.

## Adding local clues

When ten nearby buildings point to at most one topic, inspect them together. Find a particular feature on the map such as a named lake, a row of streets named for birds or an industrial site. Write a short observation that a player can check or a gloss of the local name. Keep the claim about the named feature. A house that points to a depot has no implied connection to the railway.

Reference a clue file from `local_clues` in the cards profile. See [the Vilnius examples](../configs/vilnius-card-clues.json). Give each feature its scene ID, kind, name, WGS84 point, original English clue (up to 80 characters) and a reference for additional context. The shared source, date and terms belong at file level. Confirm the label against the scene properties when editing. The build checks each pin against the representative point of the geographic feature or the centroid of the building with that ID, with a tolerance below 2 m. Check the names and translations again after a map update.

The pass considers the union of weak groups across tiles, plus isolated hosts with no suggestion. Authored stories stay in place. Eligible targets are 45–2,200 m away in a straight line. The pass assigns the most constrained houses first and favours targets that repeat least across their groups, breaking ties by distance and profile order. Some clues may remain unused. Read several adjacent houses in sequence, then follow their links. Avoid ten variations of the same observation even if the streets have different names.

### Groups with two to five topics

Add the optional `neighbours` array alongside `clues`. Use the same pin fields. The first pass uses only `clues`. A neighbour defaults to `from_topics: 2`. Set `from_topics` to 3, 4 or 5 to make new pins available only from that pass onwards. After each pass the harness recalculates the number of topics per group. It looks for groups with two, three, four and finally five topics. Each pass uses all pins available up to that point. It keeps authored stories, protects earlier clues by default and skips any change that would reduce the number of distinct destinations in another group. The goal is at least seven wherever enough distinct pins exist. Read `local_clues.two_topics.after`, `local_clues.three_topics.after`, `local_clues.four_topics.after` and `local_clues.five_topics.after` for the actual distributions.

Direct rides are considered last when assigning clues. On a card with both a local clue and a direct ride, the clue leads and **More** keeps the origin, service and destination actions. When a mapped platform and the origin of a direct ride have the same name and their points are within 10 m, show one stop row using the timetable platform and its distance. Keep separate rows for different features or more distant platforms. The report counts the primary topic only. Count the `ride` fields in the emitted cards to check total ride availability.

When comparing building footprints or lake sizes, add the measured `area_m2` to each relevant pin, including the `compare` pin. The build remeasures the mapped geometry in the scene's metric frame and rejects a difference over 1% even when the centre stays fixed. Use the footprint only for area on the ground. It cannot establish floor space or capacity.

Use a shared `theme` value on repetitive material such as numbered garden lanes. Among choices with equal gains, the harness favours a subject that appears less often in the affected groups. This is a preference, so inspect the actual mix. For a meaningful second jump, add a `compare` object with the second feature’s ID, name, kind and point. Explain the connection in the short clue. Both targets must resolve. The in-game **Explore** button flies to the first point and **Compare** flies directly to the second. Bearings in the first row start at the selected building. Describe any distance between the pair explicitly in the second row. The second point does not count towards the group score.

### Ground levels between places

Add one `{relief}` to a paired clue when a change in elevation explains the landscape. Write the sentence from the first point towards the second, for example “The ground by the stream is {relief} than at the ski school.” Use `theme` set to `relief` to spread similar observations. Check nearby buildings in the preview.

The build samples both points from the same terrain triangles as the viewer. It rejects missing samples, differences below 10 m, a missing second pin and final text longer than 80 characters. It rounds the signed difference to 5 m, inserts the direction and value in English and stores `groundChange` on the individual card. The viewer cites the city terrain model. The number describes the two selected points. It does not imply a walkable route or a difference in roof height.

### Comparing the grain of two neighbourhoods

Use `theme` set to `density` on a pair. Include `{here}` and `{there}` exactly once in the clue and mention the 100 m radius. The first count belongs to the **Explore** pin and the second to **Compare**. The build reuses the citywide index of main building centres, so circles can extend across tile boundaries. A centre on the boundary counts. A building in both circles counts once in each. Sheds and other outbuildings are excluded. The game labels these as derived map observations. Check the wording after scene changes, especially around the edge of coverage. These numbers say nothing about population or how many homes are occupied.

On a pair that links back to a frequently repeated pin, `extend_repeated` may be set to true. The normal pass runs first. Only if a group still needs variety may the new pair replace an earlier single clue. The earlier destination must be the second pin of the new pair and must remain a primary suggestion elsewhere in every affected group. Authored stories, existing pairs and rides stay protected.

## Reading the reports

The automatic build writes `report.json.cards`. The standalone build writes `cards-report.json`. The report counts authored hosts, one-seat connections, nearby points and local-only fallbacks. For each main building, score its group of ten nearest centres including itself. Favour a destination different from the ones already assigned nearby. Count distinct destination names or authored hosts in each group and list remaining groups with at most five. These groups overlap. The `local_clues` section reports the original sparse group count, reassigned hosts, distinct targets and minimum number of topics among the repaired groups. Compare saved host IDs as well as totals when the scene changes. A diverse set of destinations is a useful diagnostic, not a measure of enjoyment. Check visual and thematic repetition as well. The viewer remembers up to ten host choices per topic family so a second selection does not echo the same suggestion. The first click and its asynchronous reload agree.

The JS audit exercises actual card readers with the bundle, with no recent history, at noon for stops and at the first onward stop for each trip. It flags long generated lines, blank previews, unmarked new facts, wrong platform IDs and invalid destination coordinates. This is a data check. In-game feature properties and interaction history can change the wording.

## Format and cost

The existing facts tile has an optional `cards` dictionary keyed by building ID. The city file carries `cards.version = 2`, level references, stop districts and themes. Authored references travel in `card.sources` on the selected tile. Version 1 bundles still read their references from the city file. No new request is needed. A card contains a sourced thread, a local point with direction and optional elevation change, or a route and destination ID. The viewer looks up only the selected journey in the simulation's timetable. Old bundles retain the original layout. The platform fix works independently of the cards extension. The tile cache keeps its existing bound. Track the city vocabulary as additional citywide memory and the local readings as per-tile cost.

See the 120-story review for the comparison with the first 263 sparse groups.

The two-topic review tracks all 756 groups by their original building IDs.

The three-topic review includes the 1,476 comparisons, the local gallery and a check of retained direct rides.

The four-topic review includes all 1,976 previous groups, terrain comparisons and the matched stop check.

The five-topic review and combined gallery record the citywide baseline after the final coverage pass. For editorial maintenance, read consecutive houses in play. Different destinations can still tell similar stories.
