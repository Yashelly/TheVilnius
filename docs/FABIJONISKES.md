# Fabijoniškės • school courts and the Gedvydžių corridor

This first window covers 1.992 km² between the east edge of BIG, the northern approach to the Ukmergės viaduct and the edge of Visoriai. It crosses the municipal district boundary. Evidence and limitations · [Area config](../configs/fabijoniskes.json) · [Roof and frontage rules](../configs/vilnius-fabijoniskes-building-fabric.json)

## Build and view

Use the area checkout and a populated external source cache. The example uses the Codex cache layout. Start the preview when the browser is available.

```sh
export CITY_CACHE="$HOME/Library/Caches/vilnius-tycoon-codex"
nice ./city build fabijoniskes --tiles --strict-tile-budget --cache "$CITY_CACHE/sources"
nice npm --prefix game run build
nice ./city preview fabijoniskes --port 8930
```

Open the [tile view](http://127.0.0.1:8930/?scene=/generated/fabijoniskes-tiles/scene.json&survey=0&profile=low&shots=1&time=12:00). The standalone scene has plain fallback ground under its mapped surfaces. The city supplies the final ground. Use the same camera and switch buildings off for the street checks below.

## Reading the block

The [district walking route](https://neakivaizdinisvilnius.lt/en/routes/fabijoniskes-2/) passes the pool. Start there, then follow Gedvydžių past the school pitches to the stops at Fabijoniškių žiedas. Compare the three parallel nine-storey apartment slabs with the adjoining angled blocks. Return south past Vėtrungių 15 and the linked kindergarten wings to the second school. Both schools enclose an octagonal court. Look for the entrance notch on the southern one and the taller pair of halls toward its stadium.

School and housing comparisons · Landmarks and ordinary roofs · Street review

### Photograph register

| Reference | Observed cue | Interpretation |
| --- | --- | --- |
| [Qlviecio](https://commons.wikimedia.org/wiki/File:Qlviecio_by_Augustas_Didzgalvis.jpg), Augustas Didžgalvis (BigHead), 2023-11-04, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Warm ochre school walls, two high volumes at the road, flat dark roof, strips of light fittings and a court. Repeated pale panel blocks across the pitches. | OSM relation 2007150. Group identification on Gedvydžių 10, 14 and 18 derived from the pitch and street arrangement. Roof projections on the slabs are schematic. |
| [Fabu gimn](https://commons.wikimedia.org/wiki/File:Fabu_gimn_by_Augustas_Didzgalvis.jpg), Augustas Didžgalvis (BigHead), 2023-11-04, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Pale pink-beige walls, dark low deck, paired high ranges by the field and clipped corners. | OSM relation 943688. Entrance recess and court follow the original rings. |
| [Fabijoniškės school courtyard](https://commons.wikimedia.org/wiki/File:Fabijoniškių_gimnazijos_vidinis_kiemas.jpg), Linasjanulionis, 2022-12-28, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Regular windows above an open colonnade. | Court retained. The undercroft and individual columns remain unresolved. |
| [Kulvietis school entrance](https://commons.wikimedia.org/wiki/File:Vilniaus_Abraomo_Kulviečio_vidurinės_mokyklos_įėjimas.jpg), Tired time, 2009-06-04, public domain | Stepped entrance and high side walls. | Historical cross-check only. Use the later aerial for the roof arrangement. |

Colours, relative rises, unit dimensions and placement are estimates. Window grouping, panels, plant and light strips use synthetic templates. The masonry window preset called `interwar` conveys no construction date. The raised runs have plain walls without the photographed high windows. Photographs stay outside the repository.

Keep the three source studies independent. The area accepts a single architecture file. Its [local list](../configs/vilnius-fabijoniskes-architecture.json) carries the unchanged entries from [pool](../configs/vilnius-fabijoniskes-pool-architecture.json), [chapel](../configs/vilnius-ateities-chapel-architecture.json) and [Mandarinas](../configs/vilnius-mandarinas-architecture.json), including their references and uncertainty. Reconcile this list if a study changes. The seam script checks each entry. Never stack the three study tile sets over this district.

## Street rollout • 2026-12-12

| Street family tested | Transport role | Buildings off at game scale |
| --- | --- | --- |
| Gedvydžių two-lane secondary road with crossings and parallel paths | Feeds the school, pool and local stops | Crossings, access loops, path branches and the red cycle track remain visible. Exact school identity needs the buildings. |
| Fabijoniškių žiedas stop group | Bus turnaround and transfers | The rectangular loop and approaches read well. Individual route identities cannot be inferred. |
| Ukmergės approach and Ateities corridor | Through movement, ramp and frontage access | The divided road, turn geometry and cycle path read clearly. The standalone boundary cuts off the full viaduct and the southern continuation. |

The local-only coverage extract matches 27.712 km of roads and 44.809 km of paths inside district 4. These distances measure mapped lines. The visual judgements above come from frames 11–14. The next untested local connection is east of 25.25416 toward Visoriai. The standing queue controls which area is actually taken next.
