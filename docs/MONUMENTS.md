# Monuments and public art

Build the viewer with `npm --prefix game run build`, then use `./city build pilot` and `./city preview pilot`. Open **Monuments and public art** in the survey panel. **Try without names** shuffles the approaches and hides the inspector. **Show names** keeps the current view. Click the sculpture to inspect its documented features, reconstruction assumptions, reference date and source links. For the hound group, repeat with `neighbor`. Append `&blind=monuments` to the preview URL to start either study directly.

## Review all detailed scenes

Run `./city monuments` after building the detailed areas. It reads the verified OSM extracts from the external cache and joins stable OSM identities to geography, sculpture models and architectural hosts. It writes the per-work decisions, coordinates, source dates, reasons and area counts to `generated/vilnius-monuments.json`. Use `--markdown PATH` for a readable table. An area with zero mapped candidates and an unbuilt area are recorded separately.

| Treatment | Rule for the game camera |
| --- | --- |
| Individual | A distinctive gesture, silhouette, support or grouping identifies the specific work. Model the features visible on approach. Examples include Gediminas beside his horse, the rising arc of First Swallows and the separate leaning deportation cross. |
| Adapted | A documented common form carries the identity at this scale. Adapt the figure, stone, stele or cross and its pedestal and pose. |
| Site detail | Place the work on its wall, in the square paving or on the existing architectural host. Keep one model for the three theatre muses and their entrance. |
| Omitted | The feature is inside an inaccessible interior or the significant detail remains below the resolution of the pedestrian view. The small inscribed brass pavement blocks remain in the register. |
| Evidence needed | Preserve the mapped position and the reason a treatment could not be assigned. A point inside a building when the artist's work is known to stand outside, an unlocated mounting face or an unknown ensemble arrangement requires further evidence. |

For a dense square, review the ordinary approaches first. Give individual geometry to works whose silhouette, pose or grouping can identify them at that distance. Spend the next pass on visible supporting works, using shared forms or surface details where those preserve the identifying feature. Review an ensemble as a whole and record components already modeled with its host. Keep every mapped candidate in the register, including omissions and evidence gaps. A fixed per-square quota would discard equally legible works.

The full decision table and machine-readable review cover the 16 areas selected for this rollout. The 145 mapped nodes, two mapped ways (the Mindaugas footprint and the train enclosure), and one architectural ensemble with no separate mapped ID give 148 records. The review assigned 20 individual treatments, 14 adapted forms and 24 site details. Four site details use existing architectural models. Eleven small pavement memorials were omitted at this scale. The remaining 79 entries describe missing evidence.

The catalog now includes the figure and horse at Cathedral Square, the seated Mindaugas with regalia, the sloping pipe over the riverbank, First Swallows, the doctor and child, the basketball on five supports, individual and shared portrait forms, wall plaques and two different paving tiles. At Cathedral Square the camera stands on the square itself to see the inlays. At the theatre and former power station the artwork belongs to the existing architecture. For the preserved train, use its existing landmark view in the station scene.

Gediminas and horse · Mindaugas · First Swallows · Quay Arch · Basketball · Footprint tile · Memorial cross and train · All street-level captures

The December 5 browser pass opened all 16 scenes, captured all 54 catalog approaches without names, and selected each work by clicking its geometry. All requests stayed on the local preview origin. The four works incorporated into architecture have no separate sculpture button.

With the local preview running, use `node game/scripts/check-monuments.mjs --url http://127.0.0.1:8765 --areas old-town,pilot,neighbor` to capture every anonymous approach in those scenes and check the reveal controls. The default browser is Chrome. Pass `--browser headless-shell` to use an installed Playwright shell. Player recognition requires an unaided viewer assessment.

## Initial three-work pilot

| Work | What is visible from the approach | Game capture |
| --- | --- | --- |
| Monument to Vincas Kudirka | A standing figure in a long coat, a tall split crown behind it, and the projecting central step interrupting the sloping rose-granite base. | Square approach |
| Ray-Spear | A narrow shaft leans through the White Bridge walkway. Its picking target and references belong to the artwork. The footbridge supplies its base elevation. | Walkway approach |
| Lithuanian Hounds | Two adults and a pup share a low stone slab. An initial approach hid the pup. The final view and estimated spacing let all three heads read separately. | Park approach |

At the initial three-work checkpoint, the two areas contained 61 and 1 mapped candidate points respectively. At that checkpoint, the pilot had two catalog models and the neighbor had one. These counts cover OSM nodes tagged `historic=memorial`, `historic=monument` or `tourism=artwork` in the configured bounds. They include plaques and other small works. Polygon memorials, works represented as building ornament, and unmapped works fall outside this point count.

The normal and offline builds produced identical scene and source-manifest bytes for each area. Chrome exercised the anonymous view buttons, reveal and click selection for all three works. The viewer requested only localhost resources. The captures were checked against the documented visual cues. Independent player recognition remains unmeasured.

## Author another work

1. Set `monuments_file` in the area configuration. An empty JSON array enables candidate discovery. Build the area and inspect `geography.features` entries with `properties.public_art` for the mapped name, form, source ID and timestamp. The constructor emits geometry only for reviewed catalog entries.
2. Select a work visible from an ordinary route. Copy an entry from the [pilot catalog](../configs/vilnius-pilot-monuments.json) or [ensemble catalog](../configs/vilnius-neighbor-monuments.json). Bind the stable scene feature ID and describe the observed cues, estimated details and dated reference review. Supply an eye location on the approach and eye and target heights in metres. Views and model origins use the mapped point.
3. Choose a matching geometry recipe. The hound ensemble shares one figure form. Each member has a local offset in metres, a scale and a yaw in degrees. Its count comes from the member list. A new sculptural form needs a new recipe. An elevated work also needs its support geometry: Ray-Spear binds the deck outline and centerline. The build rejects missing targets, duplicate assignments and mismatched decks.
4. Rebuild normally and with `--offline`. Compare the scene and manifest, open the normal preview and try the approach, reveal and selection. Record which features a viewer familiar with the work identified unaided. Record a place recognised only from its surroundings separately.

Map positions derive from WGS84 OSM nodes under ODbL 1.0. Geometry uses local metres, X east, Y up, Z south. Component positions inside an ensemble are estimates unless separately surveyed. The catalogs link to the original photo and descriptive pages. Photographs serve as visual references and are not distributed as game textures. The [Kudirka description](https://www.govilnius.lt/visit-vilnius/places/monument-to-vincas-kudirka), [regional library artwork record](https://www.vilnijosvartai.lt/vietoves/skulptura-spindulys-ietis/) and [hound group photograph](https://www.govilnius.lt/visit-vilnius/places/lithuanian-hounds) document the three examples.
