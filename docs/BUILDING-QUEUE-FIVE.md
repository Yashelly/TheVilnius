# Vilnius building queue · fifth batch

This review covers the nine suggestions following the December 5 fourth batch. The inventory preserves the original source IDs across all five batches.

| Candidate | Game view or decision | Reason and evidence |
| --- | --- | --- |
| Pamėnkalnis Villa | `pilot` · game frame | The museum interprets the entire 1938 modernist villa. The projecting curved bay, narrow upper casements and sheltered porch are identifiable from its public exterior. [Sources](references/queue-five-central.md) |
| Professors' House | `pilot` · game frame | The name identifies the whole interwar apartment house at Tauro 10 as well as a history shared by its residents. Paired stacks of projecting solid balconies interrupt horizontal window bands. [Sources](references/queue-five-central.md) |
| Stasys Vainiūnas House-Museum | Keep as local context | The memorial and concert venue occupies the composer's former apartment, No. 41 at A. Goštauto 2. Keep the existing residential exterior. [Sources](references/queue-five-central.md) |
| Grigiškės Market | Keep as local context | The map records a neighbourhood trading area. Municipal information documents local outdoor trading, while the site outline supplies no roof geometry or identifiable market hall. [Sources](references/queue-five-east.md) |
| Lituanistikos židinys | Keep as local context | The Institute of the Lithuanian Language operates an interactive language exhibition at its premises. Preserve the museum point as a hosted visitor destination. [Sources](references/queue-five-east.md) |
| Vilniaus Maironio progimnazija | Keep as local context | The candidate is the school's outdoor asphalt football ground. Its enclosing way describes a playing surface and supplies no school building outline. [Sources](references/queue-five-north.md) |
| Naujoji Vilnia Deportation Memorial | `naujoji-vilnia` · game frame | The mapped rectangle at Naujoji Vilnia station encloses the preserved train. The locomotive, wooden wagons and steel-and-glass shelter form a recognizable outdoor exhibit. The separate memorial sculpture stands elsewhere in the square. [Sources](references/queue-five-east.md) |
| Raganiukės teatras | Keep as local context | The theatre occupies 691.52 square metres of leased premises inside the two-storey retail building at S. Stanevičiaus 24. Preserve the visitor destination and its shared yellow-brick host. [Sources](references/queue-five-north.md) |
| Sportima Arena | `sportima` · game frame | The mapped indoor football hall has a broad barrel vault, inclined exterior supports, a glazed arched end and paired low northern wings. [Sources](references/queue-five-north.md) |

Build the game with `npm --prefix game run build`, build the area with `./city build AREA`, then run `./city preview AREA` and select the camera by name. Each modeled exterior opens its reconstruction details and sources when selected. The building outlines use mapped data. The reference notes identify estimated facade dimensions and details.

## Game verification

At Naujoji Vilnia the camera shows the locomotive, tender and two freight wagons from the end of the display track. Moving the camera east cleared the foreground tree. The local municipal lidar tiles have incomplete coverage here, so the area uses regional Skadi elevation. The train and canopy dimensions are estimated from photographs.

At Sportima the hall and the lower north wings occupy two adjoining mapped footprints. Both open their own reconstruction records when selected. The end view shows the glazing beneath the vault, the long wall supports and the stepped wings.

The two central cameras use gaps between the mapped trees. The Tauro view shows the paired balcony stacks. At the villa the garden partly screens the upper storey. Turning off Trees and zooming out reveals the three narrow upper windows and the two offset wings. Full villa facade in the game

All four views opened at 1320 × 840 and 390 × 844. Selecting each exterior opened the matching reconstruction record on both screens. The browser recorded no application errors or external requests. Ordinary and offline builds produced byte-identical scenes and source manifests for the central district, Naujoji Vilnia, Sportima and the Riverside East control. The ordinary and offline inventory exports also matched. The next queue contains nine new source IDs and excludes the 45 suggestions reviewed to date.
