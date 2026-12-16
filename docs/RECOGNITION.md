# Three Vilnius landmarks without labels

Open the pilot preview at `/?blind=1`. Switch between **View 1**, **View 2** and **View 3** before choosing **Show names**. Each visit shuffles the views. After revealing a view, select an object to inspect its sources and the assumptions used for its geometry.

| Landmark | Details visible from the game camera | Reference study | Game captures |
| --- | --- | --- | --- |
| Europa Tower | Two rounded glass wings step down from the service spine. Bronze balcony bands and the striped rooftop antenna break the glass silhouette. The architectural top is 129 m and the antenna tip reaches 153 m. | [Architect’s gallery, height data and modeled proportions](references/europa.md) | First district build · Current view |
| White Bridge | The straight, pale-edged walkway crosses the Neris and continues over the recreation grounds. It carries the tapering *Ray-Spear* sculpture. Two curved glass pavilions with white canopy masts flank the park approach. The mapped sports courts place the crossing in its riverfront setting. | [Mapped deck, artwork location and riverfront photographs](references/bridge.md) | First district build · Current view |
| Vilnius Cathedral | Six columns support the west pediment with three rooftop figures. The dark gabled roof and chapel domes sit behind it. The separate 57 m bell tower has a round base, stepped octagons, clock faces, a dark cap and a cross. Both buildings sit on the mapped square. | [Basilica description, exterior photos and heritage records](references/cathedral.md) | First district build · Current view |

## What the constructor supplies

The [pilot catalog](../configs/vilnius-architecture.json) binds five recipes to stable source features. The constructor uses each polygon's local coordinates and, for the bridge and pavilions, the mapped walking alignment. The sculpture uses its mapped position. The game places the generated surfaces on the building base or deck profile and retains object selection, height evidence and the original feature IDs. The cathedral square and seven right-bank recreation surfaces come from the cached OpenStreetMap extract.

The photographs inform exterior geometry and colors. Individual facade panels, statues, clock markings, railing and lamp spacing, pavilion masts, and small changes in elevation are visual estimates. The reference studies record the source and uncertainty for each group of details.

## Recognition check

One independent vision model received the three 1,320 × 840 anonymous game captures together, under numbered filenames. It had no project description, list of candidates or reference photos. It identified White Bridge, Europa Tower, and Vilnius Cathedral with its bell tower. Confidence was lowest on the bridge, where the model explicitly used the recreation grounds, paired structures and skyline along with the straight deck. The tower's stepped crown and antenna and the cathedral's portico and freestanding belfry were the other reported cues. The project's player-recognition target still needs a human test.

The cached and offline pilot builds produced byte-identical scene bundles and source manifests. The pilot has 1,080 buildings and 2,208 geography features. The scene SHA-256 is `8b469a6b8d23a196c3f67f6d3174de1bcce3430231ae8ccd5632a249c3b2f122`. The adjacent area retains its original scene hash.
