# Vilnius building queue · fourth batch

This review covers the nine suggestions following the December 5 third batch. The inventory preserves the original source IDs across all four batches.

| Candidate | Game view or decision | Reason and evidence |
| --- | --- | --- |
| Museum of the Radvilas Palace | `pilot` · game frame | The restored southern museum wing at Liejyklos Street has tall arched windows and a curved attic over a pale facade. The current exterior follows the museum photograph. The GRPK footprint, three mapped storeys and court-side entrance distinguish this wing from the northern pavilions. [Sources](references/queue-four-palaces.md) |
| National Museum of Lithuania (New Arsenal) | `pilot` · game frame | The New Arsenal at Arsenalo 1 has a six-column portico, arched central opening and long two-storey wings. The model represents the documented exterior before reconstruction. [Sources](references/queue-four-museums.md) |
| Palace of the Grand Dukes of Lithuania | `pilot` · game frame | The reconstructed residence encloses the Grand Courtyard. Mapped building parts distinguish the elevated southern range, dormers and stair tower. The arched gallery faces into the courtyard. Window spacings, trim, arcades and remaining wing heights are estimated. [Sources](references/queue-four-palaces.md) |
| General Jonas Žemaitis Military Academy Museum | Keep as local context | The Academy describes an institutional collection on the history of officer education. The mapped museum point identifies a visitor use. The public museum evidence supplies no distinct exterior for an individual model. [Sources](references/queue-four-museums.md) |
| Grigiškės Stadium | Keep as local context | The mapped ground serves community football. A funding record identifies a project to adapt it for community sport. The sources establish the playing site but do not document the completed form of a spectator building. [Sources](references/queue-four-districts.md) |
| Lazdynai Market | Keep as local context | The municipal planning report identifies a neighbourhood marketplace on Architektų Street. The mapped rectangle records the trading site. The evidence does not establish a distinctive permanent market hall. [Sources](references/queue-four-districts.md) |
| Žalgiris Stadium (former LFF Stadium) | `liepkalnis` · game frame | The Liepkalnis football ground has three distinct spectator stands around the main pitch. FK Žalgiris identifies the east and south supporter sections, and the covered west stand and adjacent practice pitch are visible in aerial imagery. [Sources](references/queue-four-districts.md) |
| Lithuanian Centre for the Blind and Visually Impaired sports grounds | Keep as local context | The education ministry identifies an outdoor school sports complex with adapted playing surfaces. The mapped polygon represents the athletics grounds. Retain the outdoor activity destination. [Sources](references/queue-four-districts.md) |
| Lithuanian Museum of the History of the Blind | Keep as local context | The exhibition on the history of the blind community occupies the Lithuanian Audiosensory Library at Skroblų 10. Retain the visitor destination within the library. [Sources](references/queue-four-museums.md) |

Build the game with `npm --prefix game run build`, build the area with `./city build AREA`, then run `./city preview AREA` and select the camera by name. Each modeled exterior opens its reconstruction details and sources when selected. The building outlines use mapped data. The reference notes identify estimated facade dimensions and details.

## Game verification

All four views were opened anonymously at 1320 × 840 and by name at 390 × 844. Selecting each exterior opened the matching reconstruction record on both screens. The palace cameras were adjusted during review to show the southern Radvila wing from the street and the arcades and tower from inside the grand-ducal courtyard. A geometry test also checks for an unobstructed view of the sky at a point in the courtyard. The stadium camera shows the main pitch with three stands and the neighbouring practice pitch. Conventional line markings on the practice pitch are estimated.

The ordinary and offline builds produced identical scenes and source manifests for the central district, Liepkalnis and the Riverside East control. Estimates for dimensions and details appear in the model inspectors and in the individual source notes.
