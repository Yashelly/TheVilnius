# Pašilaičiai south

The playable rectangle runs north from the two Justiniškės scenes through the Medeinos and Gabijos estates to BIG and Domus Pro. The bypass scene sets the west cut. Ukmergės runs along the join to Fabijoniškės. Frame · Area review · Inventory.

## Build and view

Use the area checkout and a populated source cache. The second root supplies read-only sources checked against their receipts. The terrain is Skadi. No LiDAR acquisition is needed.

```sh
export CITY_CACHE="$HOME/Library/Caches/vilnius-tycoon-codex"
export DST="$CITY_CACHE/sources"
export SRC="$HOME/Library/Application Support/Vilnius Tycoon/sources"
export CITY_SOURCE_ROOTS="$SRC"
nice ./city build pasilaiciai-south --tiles --strict-tile-budget --cache "$DST" --source-root "$SRC" --offline
nice npm --prefix game run build
nice ./city preview pasilaiciai-south --port 8930
```

Open the [tiled game view](http://127.0.0.1:8930/?scene=/generated/pasilaiciai-south-tiles/scene.json&survey=0&profile=low&shots=1&time=12:00). The standalone scene has plain fallback ground under mapped surfaces. The city supplies the final ground.

## Roof walk

Begin at Medeinos 27. The small peaked entrance marker and unequal roof heads separate the school from the residential slabs. Move north to Gabijos 8 and compare the raised stair head with the long classroom facade. Finish at Pašilaičių 13, where the flat roof wraps an octagonal court. The newer Gabijos g. 2C building across the playing fields has two smaller courts. It retains its mapped school family.

School comparisons · Shopping centres · Housing and forecourts

### Photograph register

| Building | Visual evidence | Approximation |
| --- | --- | --- |
| Gabijos gimnazija | [Tired time, 12 June 2009, public domain](https://commons.wikimedia.org/wiki/File:Gabijos_gimnazija.jpg) and [Prancuze, 10 September 2013, CC BY-SA 3.0](https://commons.wikimedia.org/wiki/File:Vilniaus_Gabijos_gimnazija.JPG) show two rows of windows, a recessed entrance and a flat parapet. The later photograph shows a cool mauve-grey finish. | The plan retains the mapped courtyard. Rear rise estimated from the extra mapped level. |
| Aleksandro Puškino | [Tired time, 4 June 2009, public domain](https://commons.wikimedia.org/wiki/File:Vilniaus_Aleksandro_Puškino_vidurinė_mokykla.jpg) shows three classroom rows, pale panels and a taller stair block. | Stair side and rear heights are inferred. The entry porch is unresolved. |
| Medeinos | [Prancuze, 28 May 2015, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Vilniaus_Medeinos_pradinė_mokykla.JPG) shows pale walls and a dark triangular entrance between two rectangular rooftop heads. | A short hip marks the entrance. Glazing, timber posts and precise orientation are unresolved. |
| BIG | [Andrius Paulavičius, 6 August 2024, CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Prekybos_centro_Big_Vilnius_fasadas.jpg) is the existing study reference. | Reuse the orange fascia, rounded entrance, low folded hall and service boxes. |
| Domus Pro | [UNITECTUS](https://unitectus.lt/lt/project/prekybos-centras-domus-pro-vilnius.html) and the [operator aerial](https://domus-pro.lt/file/2022/12/05/B_DJI_0021_2.jpg) from the existing study. No image redistribution assumed. | Reuse the red frontage, two photovoltaic arrays, office fins and mechanical enclosure. |

The [2023 Gabijos view](https://commons.wikimedia.org/wiki/File:Pasilaiciai_2023_Gabijos_by_Augustas_Didzgalvis.jpg), [2020 Pašilaičiai view](https://commons.wikimedia.org/wiki/File:Pasilaiciai_by_Augustas_Didzgalvis.jpg) and [2020 Perkūnkiemis view](https://commons.wikimedia.org/wiki/File:Perkunkiemis_by_Augustas_Didzgalvis.jpg) by Augustas Didžgalvis (CC BY-SA 4.0) informed the flat-roof estate context. They do not establish the present finishes of the new school or individual residential towers. No reference photos are embedded.

## Street rollout · 13 December 2026

Buildings off · Mapped distances

| Family | Role | Recognition with buildings hidden |
| --- | --- | --- |
| Gabijos curves and Medeinos loops | School access, local circulation and paths | Curves, court paths and tree belts survive. The two school entrances cannot be identified from street geometry alone. |
| Ukmergės divided arterial | Through traffic, stops and retail access | Parallel carriageways, long islands, frontage access and the red cycle track remain distinct. The edge cuts off part of the eastern approach. |
| Pavilnionių approach | Retail and western feeder | Turning lanes, crossings and parking branches are readable. The precise shopping destination depends on buildings. |

Next untested Track A area is Žirmūnai north. Municipal coverage is separate from recognition and resident acceptance.
