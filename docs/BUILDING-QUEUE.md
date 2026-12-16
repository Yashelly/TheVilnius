# Vilnius building queue · December 5, 2026

All eleven curated positions have playable views. The three residential positions cover eleven real buildings. Review of the nine suggestions in the December 3 inventory snapshot added three more models. The updated inventory links each accepted place to its area, camera and scene geometry. The next nine automated suggestions are a new batch. [Candidate inventory](INVENTORY.md)

## Open the models

Build the viewer with `npm --prefix game run build`. Run `./city build AREA` followed by the preview command for the desired row. Choose the place in the camera controls. Streetscape cameras are under **Street frontages** and have a **Street approach** button. Selecting the model opens its dimensions, assumptions and sources. To open a specific camera directly, append `&view=ID` to the scene URL printed by the preview. Add `&blind=1` for landmarks or `&blind=streets` for frontage studies.

| Preview command | Curated views | Views added after review |
| --- | --- | --- |
| `./city preview pilot` | Green Bridge, King Mindaugas Bridge, National Gallery of Art | Castellan's House |
| `./city preview stotis` | Railway station, bus station, Halė Market | |
| `./city preview old-town` | Gaono Street perimeter block, MO Museum | |
| `./city preview snipiskes` | Wooden houses on Krokuvos and Kintų | |
| `./city preview west` | Lazdynai apartment courts, Television Tower | |
| `./city preview taxi-park` | | Auto Museum at the former Taxi Park |
| `./city preview karoliniskes-arena` | | BFA Arena |

Both road bridges connect to mapped street nodes on each bank. The Stotis geometry supports a trace from the railway entrance to the coach station and onward to Halė Market. The measured legs are approximately 206 m and 650 m. At Gaono Street 8 the footprint has an inner ring and the roof leaves the courtyard open. [Bridge alignments and stairs](references/road-bridges.md) · [Station transfer, museums and tower](references/stations-and-museums.md) · [Residential ensembles and eye-level views](references/residential-ensembles.md)

## Decisions on the original nine suggestions

| Suggested place | Exterior decision and evidence |
| --- | --- |
| Castellan's House | Individual model. The GRPK and OSM outlines agree. The western terrace faces the forecourt beneath the hill. The four cellar entrances, upper window row, pale plaster, roof dormers and chimneys follow museum descriptions and exterior photographs. The 6.4 m wall baseline comes from two registered storeys. The hip, stair rise and forecourt datum offset are estimated. [Museum](https://lnm.lt/en/museums/castellans-house/) · [Exterior](https://www.govilnius.lt/images/661e63b579491f9ed3b7c382) · [Map](https://www.openstreetmap.org/way/318804917) |
| Automuziejus Vilnius | Individual model of the shared Taxi Park. Two mapped building parts give seven and two floors. The mapped curved drive joins the lower roof car park. The operator directs visitors up this ramp and describes twin spirals inside. Facade bays, parking markings and the 3.2 m storey height are estimates. [Operator directions](https://automuziejus.lt/en/for-visitors/) · [Building history](https://automuziejus.lt/en/venue/) · [Roof drive](https://www.openstreetmap.org/way/272848112) |
| BFA Arena | Adapted air dome on the mapped outline of a full-size indoor football pitch. Transverse seams, entrance vestibule and a 24 m estimated crown follow the operator's exterior photograph. [Academy](https://bfavilnius.lt/bfa-arena/) · [Map](https://www.openstreetmap.org/way/824096947) |
| Money Museum | Keep the two-floor museum as premises in the existing bank building. The operator's visitor address and the mapped point identify the corner on Totorių Street. [Museum](https://www.pinigumuziejus.lt/en/contacts) · [Map](https://www.openstreetmap.org/node/1885116687) |
| Beatričė's House | Keep the memorial apartment in the existing five-storey residential footprint at A. Vienuolio Street 12. The collection and visitor experience occupy an individual flat. [Museum](https://vilniausmuziejus.lt/en/museum-branch/beatrices-house/) · [Map](https://www.openstreetmap.org/node/3461138847) |
| Active Vilnius Arena | Retain the mapped hall as a basketball destination. The operator documents works at Ozo 14A. A more detailed public entrance would need exterior evidence after those works. [Facility report](https://www.activevilnius.lt/upl/media/Active_Vilnius_2024_m._finansin%C4%97_ataskaita.pdf#page=12) · [Map](https://www.openstreetmap.org/way/87207749) |
| Antakalnio progimnazijos stadionas | Keep the outdoor school sports grounds. The school lists football at this stadium. The way marks a site boundary and gives no dimensions for stands or a gate. [School](https://antakalnio.lt/tvarkarasciai/mokamu-bureliu-tvarkarastis) · [Map](https://www.openstreetmap.org/way/48398524) |
| Benedict's Market | Keep the hipped retail hall as one destination at Ukmergės 259A. The operator describes stalls sharing its roof. [Operator](https://benediktoturgus.lt/) · [Map](https://www.openstreetmap.org/way/73015913) |
| Tuskulėnai exhibition | Keep the exhibition as premises in the White Manor. The museum locates it in the basement at Žirmūnų 1N. [Memorial museum](https://www.tuskulenumemorialas.lt/en/nuolatines-ekspozicijos/tuskulenu-dvaro-paslaptys/) · [Map](https://www.openstreetmap.org/node/5649497180) |

## Reproduce the review

The pilot uses national cadastral footprints. Six additional areas use bounded OSM outlines, including multipolygons and their courtyards. Municipal classified ground returns supply terrain. The area builds preserve WGS84 geometry and measure in Lithuania TM (EPSG:3346) and local metres. The municipal vertical datum and redistribution terms remain unverified. For background heights the adapter reads mapped heights or storeys, then checks classified roof returns and falls back to documented massing rules. The six new area samples had no class 6 roof returns. The game inspector marks published dimensions, estimates and synthetic heights. The raw acquisitions and their SHA-256 receipts stay in the external cache. The architectural references supplied dimensions and visual evidence for original geometry. [OSM attribution and ODbL](https://www.openstreetmap.org/copyright) · [Municipal lidar](https://maps.vilnius.lt/lt)

The desktop check uses the real preset, reveals its name, then picks a building or bridge on the canvas and reads its inspector. The anonymous reviewers saw numbered 1,320 × 840 game frames. One reviewer saw six images and another saw eight, with no candidate list or web lookup. They identified both road bridges, the railway station and television tower, and tentatively identified the National Gallery, Halė Market and MO Museum. They could describe the residential types, the air dome, the garage complex and the historic house. The first bus station frame read as a glazed pavilion. Changes from these reviews include a view of the boarding area, a clearer gallery entrance, continuous roof access at the Taxi Park and a terraced frontage at Castellan's House. A fresh reviewer identified the revised coach station by the bus and parallel shelters and tentatively recognized the gallery and MO. The garage's roof parking and driveway were visible, while the museum inside remained difficult to identify from the exterior. The exercise records agent observations. Player recognition remains unmeasured.

The verification covered eight scenes, including the Riverside East control. The ordinary cached build and independent offline output produced identical scene and source files for each. Desktop and 390 × 844 browser checks loaded local resources only. The district coverage snapshot records each scene hash and manifest hash. Building queue snapshot

```sh
npm --prefix game run build
for area in pilot neighbor stotis old-town snipiskes west taxi-park karoliniskes-arena; do
  ./city build "$area" || exit 1
  ./city build "$area" --offline --output /tmp/vilnius-queue-rebuild || exit 1
  cmp "generated/$area/scene.json" "/tmp/vilnius-queue-rebuild/$area/scene.json" || exit 1
  cmp "generated/$area/sources.json" "/tmp/vilnius-queue-rebuild/$area/sources.json" || exit 1
done
./city inventory vilnius --offline
./city street-coverage vilnius --offline
.venv/bin/python -m unittest discover -s tests
node --test game/tests/*.test.js
```
