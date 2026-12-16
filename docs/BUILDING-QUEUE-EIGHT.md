# Vilnius building queue · eighth batch

Two sites received individual models, four received adapted exteriors or infrastructure, and three remain local context. The original source IDs are preserved in the inventory.

| Candidate | Treatment | Game view and evidence |
| --- | --- | --- |
| Armeno Babayano galerija | Local context | The artist’s studio and exhibition rooms at A. Stulginskio 5 occupy part of a five-storey street block. The published interview and opening report confirm the historical venue. Current business operation is unverified. [Sources](references/queue-eight-central.md) |
| AV17 gallery | Local context | The gallery publishes Totorių 5 as its address, and the 2026 gallery weekend lists unit 5–5. The point falls within a two-storey street building whose ordinary roof and enclosing block already represent the premises. [Sources](references/queue-eight-central.md) |
| Chapel of Saint Casimir | Adapted game view | The chapel occupies the cathedral’s southeast corner. Its square sandstone bay, windowed octagonal drum, dark dome and lantern are part of the existing cathedral model. A dedicated square-side camera frames the chapel and its host. [Sources](references/queue-eight-central.md) |
| Biblijos Kelias Prayer House | Adapted game view | The mapped rectangle, long dark red gable, light plaster and cross on the south end identify the prayer house inside the Ukmergės block. The published elevations distinguish the existing hall from a proposed taller north end. Window spacing, entrance detail and colours are estimated. [Sources](references/queue-eight-prayer-house-and-viaduct.md) |
| Domus Pro | Individual game view | The low retail hall has red framed panels wrapping the road corner, a photovoltaic roof and a stepped fitness wing adjoining a six-floor glazed office. The owner and architect identify all three parts of this phased complex. [Sources](references/queue-eight-districts.md) |
| Former Rupert Arts and Education Centre | Individual game view | The former Rupert centre at Vaidilutės 79 has projecting timber studio bays, striped roof planes and a ramp to the glazed gallery. The operator moved to Mindaugo 15 in 2025. This model represents the original architectural landmark. [Sources](references/queue-eight-rupert.md) |
| Architektų Street over Laisvės Avenue | Adapted game view | A three-lane deck with two separate walking and cycling alignments crosses the divided Laisvės Avenue. The road deck family follows the surveyed map alignments. The earlier Architektų review covers the separate crossing over Oslo Street. [Sources](references/queue-eight-prayer-house-and-viaduct.md) |
| Gudeliai Hillfort | Local context | This wooded archaeological spur above the Sudervėlė is a terrain and vegetation landmark. The municipal survey documents the forested slopes and foot access. There is no documented standing fortification to model. [Sources](references/queue-eight-districts.md) |
| Balsiai Community Football Ground | Adapted game view | The community’s small football ground uses a mapped 41 × 20 m pitch, striped mini-goals and end nets. A reusable small pitch recipe reproduces it at playing scale. [Sources](references/queue-eight-districts.md) |

## Reproduce the review

Build the game with `npm --prefix game run build`. Run `./city build AREA` and `./city preview AREA`, then open the named camera. The prayer house and both Domus Pro buildings have their own pick targets. The chapel shares the cathedral pick target. The Laisvės Avenue viaduct uses the Lazdynai road view and can also be inspected with buildings hidden. Viaduct without buildings

The successor queue excludes all 72 numbered reviews. Its next nine suggestions are Artery, de Choiseul (de Reuss) Palace, the foundations of the former church of St Anne and St Barbara, the Latter-day Saints church, Pupa shopping centre, the Erfurto Street crossing, the Lietuvių namai school stadium, Jeruzalė market and Karoliniškės market.

At 1320 × 840 and 390 × 844, the chapel, prayer house, arts centre, shopping centre and football ground opened their inspection cards. Both Domus Pro buildings could be picked separately in the same frame. The viaduct was inspected with the buildings visible and hidden. The final browser run reported zero console errors, page errors or external requests. Cached rebuilds reproduced the scenes and source manifests. The model notes distinguish source measurements from estimates, including local ground heights where municipal lidar coverage was incomplete.
