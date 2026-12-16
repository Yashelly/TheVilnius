# Vilnius Tycoon

**[Explore Vilnius in your browser](https://thevilnius.com/)** · [Build a district](#build-a-district) · [City credits](#license-and-credits) · [Tyaicoon engine](https://github.com/shalenchanka/Tyaicoon)

[![Cathedral Square and the bell tower at night in Vilnius Tycoon](game/public/social/home.jpg)](https://thevilnius.com/)

Vilnius Tycoon is a 3D reconstruction of Lithuania’s capital and a transport simulation in development. Follow a trolleybus across the Green Bridge, look for the red roofs around Town Hall Square or turn the clock forward to watch the streetlights come on. The city follows a simulated timetable. The street atlas covers all 21 municipal districts, with different levels of building detail.

[Visit Town Hall in daylight](https://thevilnius.com/?cam=25.28747,54.67895,185,206,59&time=14:30&season=summer) · [Return after dark](https://thevilnius.com/?cam=25.28747,54.67895,185,206,59&time=22:20&season=summer)

## Spot a building we got wrong?

Some buildings are approximations, especially their heights, roofs and façades. Sorry if we got your favourite Vilnius landmark (or your own house) wrong! If you know how to fix it, we’d love a [pull request](https://github.com/shalenchanka/TheVilnius/compare). A street address and a link to a reference photo would help us check the details.

## Build a district

Start with Town Hall Square. Use Git, Python 3.14, Node.js 24, npm and curl on a system with POSIX file locking and symlinks. The first build downloads geographic inputs from external providers. Allow space for a multi-gigabyte source cache. Service availability and source revisions can affect the result.

```sh
git clone https://github.com/shalenchanka/TheVilnius.git
cd TheVilnius
python3 scripts/tyaicoon.py --fetch
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix game ci
npm --prefix game run build
./city build town-hall --tiles
./city preview town-hall-tiles
```

Open the first URL printed by the preview server. Drag to move, scroll to zoom, hold Alt while dragging to rotate and press Home to return. The second URL opens Survey mode. A standalone district ends at its configured boundary. Add `&ground=1` to the preview URL to use the district without citywide ground imagery.

Run the following commands from a second terminal in the project directory. The offline rebuild uses the saved source files. St Anne’s Church has a different footprint and needs its own first download.

```sh
./city build town-hall --tiles --offline
./city build st-anne --tiles
./city preview st-anne-tiles --port 8766
```

Set `CITY_CACHE` to choose a source directory outside the checkout. The defaults are `~/Library/Application Support/Vilnius Tycoon/sources` on macOS and `$XDG_DATA_HOME/vilnius-tycoon/sources` on Linux, falling back to `~/.local/share/vilnius-tycoon/sources`. Generated scenes and source receipts stay local. Once built, a district runs without contacting the GIS providers.

## How the city is built

| Explore | Start here |
| --- | --- |
| Building forms and rooflines | [Old Town](docs/OLD-TOWN.md), [building families](docs/BUILDING-FABRIC.md), [architectural references](docs/references) |
| Streets and movement | [Street atlas](docs/STREET-ATLAS.md), [traffic model](docs/TRAFFIC-BEHAVIOUR.md), [trolleybus wires](docs/TROLLEYBUS-WIRES.md) |
| City life | [Fountains](docs/FOUNTAINS.md), [street lighting](docs/STREET-LIGHTING.md), [waterways](docs/WATER.md) |
| Implementation | [City configurations](configs), [Vilnius adapters](harness), [browser viewer](game), [shared engine setup](docs/SHARED-CORE.md) |

This December 2026 source snapshot includes the city recipes, viewer integrations, tests and selected research notes. The engine is fetched at the [pinned revision](tyaicoon.lock). Production archives, deployment credentials, original downloads and internal review captures are excluded. Some research notes refer to historical checks and files outside the snapshot.

### Run the tests

```sh
npm --prefix game test
NODE_OPTIONS="--preserve-symlinks --preserve-symlinks-main" .venv/bin/python -m unittest discover -s tests
```

Some checks skip when their optional local scenes or measurement fixtures are absent.

## License and credits

**Original city artwork © 2026 Viktoryia Shalenchanka** is licensed under [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/) ([full text](LICENSE)). When sharing the artwork, credit the creator, link to the license and indicate changes. Share adaptations under the same license. See the [in-game credits](configs/vilnius-credits.json).

The artwork license covers the original creative depiction of Vilnius, including the cover above. Software, geographic databases, source photographs, third-party works and trademarks have separate terms. The [Tyaicoon engine and shared construction tools](https://github.com/shalenchanka/Tyaicoon#license) use GPL-3.0-or-later. See the [software and font notices](https://github.com/shalenchanka/Tyaicoon/blob/main/game/THIRD_PARTY.md). This snapshot adds no separate license for city-specific software.

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Streets and footprints were clipped, matched and simplified.
- [GRPK](https://data.gov.lt/datasets/1302/), [Registrų centras](https://data.gov.lt/datasets/1351/) and [ORT10LT © NŽT, © VšĮ SSVA](https://data.gov.lt/datasets/2564/?resource_version=1276) are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The viewer groups register addresses by location. Ground colours are adapted from aerial imagery. Roofs, façades and heights combine measurements and estimates.
- JUDU, ID Vilnius and Vilniaus apšvietimas provide transport and municipal sources. Review the [source terms and open questions](docs/PUBLIC-DATA-TERMS.md) and each scene’s source records before redistributing generated data.
