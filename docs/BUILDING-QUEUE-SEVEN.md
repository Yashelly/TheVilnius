# Vilnius building queue · seventh batch

This review covers the nine suggestions following the December 5 sixth batch. The inventory preserves the original source IDs across all seven batches.

| Candidate | Game view or decision | Reason and evidence |
| --- | --- | --- |
| Vaidila Theatre Building | `pilot` · game frame | The theatre point identifies the former railway club at Jakšto 9. Its pale brick street wing, arched windows and projecting turret with a pointed metal cap mark the entrance to the courtyard. [Sources](references/queue-seven-central.md) |
| Ivan Luckievič Belarusian Museum | Keep as local context | The city leases 242.59 m² across two floors at Vilniaus 20–1C for the Belarusian centre and museum. The point identifies this shared cultural destination within the street block. [Sources](references/queue-seven-central.md) |
| Vytautas Kasiulis Museum of Art | `pilot` · game frame | The national museum occupies a freestanding neoclassical building beside the river. Its projecting pediment and four columns are recognizable from the public lawn. [Sources](references/queue-seven-central.md) |
| St. Peter and St. Paul's Church | `peter-paul` · game frame | The pale twin-tower front, long nave and red crossing dome identify the church on the approach from Antakalnio Street. The mapped roof parts and atlas photograph establish the exterior silhouette. [Sources](references/queue-seven-special.md) |
| Akropolis Mall | `akropolis` · game frame | The long shopping arcade, low two-tone roof, raised office volume and freestanding steel gantry distinguish the Ozo Street shopping centre from the surrounding retail buildings. [Sources](references/queue-seven-mall.md) |
| Composers’ House | `composers-house` · game frame | The Composers’ Union clubhouse has a projecting upper hall and folded butterfly roof in a wooded housing ensemble. The queue footprint identifies the clubhouse itself. [Sources](references/queue-seven-special.md) |
| Vingis Botanical Garden | `vingis-garden` · game frame | The university identifies its interwar hothouse as an exhibition venue. Its tall chimney, brick boiler house and low glazed range form a recognisable pair within the larger garden. [Sources](references/queue-seven-west.md) |
| Architektų Street Viaduct | Keep adapted infrastructure | The mapped beam deck carries a three-lane scheduled bus street, a parallel footway and a cycle path. Preserve the recurring road crossing and its access in the Lazdynai street network. [Sources](references/queue-seven-west.md) |
| Grigiškės Suspension Footbridge | `grigiskes-bridge` · game frame | The pedestrian crossing links Grigiškės to Salos over the Vokė. The red timber deck, low railings, dark portals and fine suspension cables form a local landmark. [Sources](references/queue-seven-west.md) |
| Europa Shopping Centre (additional request) | `pilot` · game frame | The square-facing entrance and large curved glass passage identify the three-storey shopping centre. The architect treats the shopping centre, car park and tower as distinct parts of the Europa complex. [Sources](references/queue-seven-central.md) |

Build the game with `npm --prefix game run build`, build the area with `./city build AREA`, then run `./city preview AREA` and select the camera by name. Each modeled exterior opens its reconstruction details and sources when selected. The building outlines use mapped data. The reference notes identify estimated facade dimensions and details.

## Game verification

All eight modeled sites opened their reconstruction cards at 1320 × 840 and 390 × 844. Eleven model parts can be inspected across the eight sites. The shopping centre, its parking wing and the existing Europa tower have separate pick targets. The daylight views loaded entirely from the local preview. The pale columns at the Kasiulis museum have low contrast against the facade at the default distance.

The Lazdynai viaduct also has a buildings-off view. Both show the upper deck crossing the divided road. Detailed supports and measured clearances are unavailable.

Ordinary and cached builds produced byte-identical scenes and source manifests for the pilot, Akropolis, the church, the Composers’ House and the neighbouring control area. The offline inventory reproduced all six exports. Its nine new source IDs are distinct from the 63 numbered reviews. The next batch contains Armeno Babayano galerija, AV17 gallery, Chapel of Saint Casimir, Biblijos kelias, Domus Pro, Rupert, a second Architektų Street crossing (OSM way 1412490711), Gudeliai hillfort and Balsių stadium. The additional Europa review leaves those nine slots intact.
