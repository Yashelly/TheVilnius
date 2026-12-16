# Six landmarks and two street studies

The pilot now spans six landmark views. Open `/?blind=1` to try them in a shuffled order. The independent street exercise opens at `/?blind=streets`. Choose **Show names** to reveal the current place, then click buildings for the underlying sources. Select **Street approach** at Gediminas Castle Tower for a second view from a mapped pedestrian path about 138 m southwest of the tower, at an eye height of 2.2 m.

## What changed on the map

The earlier scene is the build at Git revision `7854b97`. Each pair below uses the same camera, viewport and lighting. The earlier geometry includes the original three landmark recipes. Photos supplied visual references for newly authored geometry. The game loads its local scene bundle and uses no online map tiles or photo textures.

| Place | Before and after | Evidence visible in the model |
| --- | --- | --- |
| Hotel Lietuva | Before · After | A two-storey podium carries a narrow tower on a separate OSM part outline. The architectural top reaches the published 85.3 m. Horizontal window bands, the glazed crown and the adjoining eight-storey hotel extension distinguish the rectangular tower from Europa. |
| Gediminas Castle Tower | Before · After · Pedestrian approach | Eight brick faces, a fieldstone base, arched openings, a roof parapet, the Lithuanian flag and two short mapped wall fragments sit on the sampled hill. The tower's 20 m height is an OSM estimate. The eastern map boundary cuts through the hillside. |
| National Opera and Ballet Theatre | Before · After | Pale solid wings frame the dark glazed foyer and its amber pendant lights. Broad entrance stairs and a raised stage tower create the stepped silhouette. The five-storey registry record supplies a 16 m baseline. Individual roof elevations are photographic estimates. |
| Gediminas Avenue | Before · After | Five buildings between Vilniaus and Totorių streets use individually assigned masonry treatments. The former city hall has arched bays, shop openings, a curved pediment and a sloped roof behind its cornice. |
| Konstitucijos Avenue and Europa Square | Before · After | Three buildings use glazed office bays or the shopping centre's banded frontage. Europa Tower and Hotel Lietuva retain their individual recipes. |

The reference studies list source photographs, mapped features, dimensional choices and exceptions. [Landmarks](references/next-landmarks.md) · [Street frontages](references/streetscapes.md)

## Recognition check

Six independent vision agents each received **one** numbered 1,320 × 840 PNG. The filename, directory and instructions contained no geographical clue. Each reviewer gave a first answer and its visual cues without consulting another picture, a candidate list or the web. Interface labels were hidden, and the OSM attribution remained visible.

| Image subject | First answer | Cues reported |
| --- | --- | --- |
| Europa Tower | Europa Tower, tentative | Rounded glass front, stepped crown and thin antenna behind the river. |
| White Bridge | White Bridge | Straight pedestrian deck, recreation bank, and the different hotel and Europa towers in the skyline. |
| Vilnius Cathedral | Vilnius Cathedral with its bell tower | Classical portico and dark nave roof, beside the separate clock tower. |
| Hotel Lietuva | Radisson Blu Hotel Lietuva, moderate confidence | Slab tower, close horizontal bands, contrasting top-floor glazing and broad low podium. |
| Gediminas Castle Tower | Gediminas Castle Tower | Faceted red-brick keep, rough stone base, narrow arched windows and flag. |
| National Opera and Ballet Theatre | Lithuanian National Opera and Ballet Theatre | Large dark glazed facade, gold features, pale wings, stepped approach and roof volumes. |

All six first answers identified the landmark. The reviewers share a model family. This single-image exercise measures their recognition under these conditions. The separate player-recognition target still needs a human study.

The two street images were reviewed individually with an open question about the character of the street. On the first attempt the historic block read as ordinary mid-rise buildings. A closer oblique view and the G9 restoration photographs informed a second pass on its arches, pilasters, pediment and green roof. A fresh reviewer identified a historic central street from the arched windows, cornice and continuous frontage. A separate reviewer identified the modern business quarter from the glass tower, regular curtain-wall bays and open square.

The offline and normal cached builds produced byte-identical scenes and source manifests for both configured areas. The final pilot scene SHA-256 is `14572836e802f163aa731ec6f183fb7e81a4e800289d766d200e3d762a8f954b`. Desktop and 390 px-wide browser checks exercised the six- and two-camera pools, reveal, picking and the neighboring area. The viewer fetched only localhost resources.

## Citywide selection

The inventory covers the municipality. The game currently renders the pilot and a neighboring test area. A marks ordinary context, B marks a locally adapted family, and C marks an individual landmark. Candidate review uses visibility, neighborhood identity and relevance to a travel route or destination. Service frequency and observed passenger demand have separate fields and dates. A typical bridge or stop can have a major network role. [Inventory, counts and next queue](INVENTORY.md)

## Monuments and public art

Review monuments as a distinct part of city authoring. They belong in the streets, squares and bridge approaches where players encounter them. Use the existing city inventory and landmark recipes. For each reviewed work, tie the mapped object to a dated reference view and record which features are observed and which dimensions or details are estimated.

Choose the level of detail from an ordinary game view. Give an individual recipe to a work whose distinctive outline helps players recognise a place. For a smaller local work, start with a shared form such as a bust, standing figure or relief and adapt the features visible on approach: pose, plinth proportions or the gap between figures. In a dense ensemble, preserve the documented count where known, spacing, scale and orientation, then give individual attention to the pieces that distinguish one approach from another. Leave unknown subjects and gaps in coverage explicit.

The [monument study](MONUMENTS.md) implements the first three approaches. Use the existing Kudirka memorial as the first review case. From across the square, check whether the tall split granite form and the smaller standing bronze figure in front read together. At White Bridge, review the taper and lean of *Ray-Spear* where it crosses the deck. For each test, show someone familiar with the work an unlabelled capture from a normal approach. Record what they recognised and which visible feature gave it away. If they name the location from the surrounding buildings alone, record recognition of the place and leave recognition of the artwork open.
