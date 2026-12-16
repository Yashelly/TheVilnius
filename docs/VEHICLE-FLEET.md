# Vehicle fleet and road traffic

Research and proposed first build for the Vilnius transport harness, 5 December 2026. The existing game milestones cover streets and stops. Phase 5 of the performance plan owns moving-object budgets and how the renderer displays traffic. The transport harness should supply vehicle bodies, liveries, dated service and road measurements. Performance plan · [Built stops](TRANSPORT-STOPS.md)

## Vehicles in the timetable

The cached JUDU schedule for Friday 4 December gives the following workload. Apply the calendar and its exceptions, count distinct active route and trip IDs, then count trips whose first arrival is at or before 08:00 and whose last arrival is later. Times are on the Vilnius service clock, including departures after midnight assigned to the previous service day. Service families below use the Vilnius feed's route ID prefix. Express includes the separate 3G-A variant. A scheduled trip establishes service, direction and destination. The body assigned to that departure needs separate evidence. [JUDU feeds and terms](https://judu.lt/atviri-duomenys/) · [Calendar reader](../harness/inventory_transit.py)

| Published service family | Route IDs | Trips on service day | Trips underway at 08:00 |
|---|---:|---:|---:|
| Ordinary bus | 83 | 7,059 | 303 |
| Express bus | 7 | 1,912 | 90 |
| Night bus | 9 | 186 | 0 |
| Trolleybus | 16 | 2,890 | 150 |
| Total | 115 | 12,047 | 543 |

Schedule archive SHA-256 `66350089f6b0fb84ae94a5d7bcfae87ee3a87fd455b7d662ab36441626f756a6`. The fleet workload excludes terminal layovers and depot moves. The Neris passenger boat has a separate summer timetable. Its 2026 season ended on 31 October. Seasonal inventory

## First vehicle library

| Family | What a player should recognize | Evidence and limits |
|---|---|---|
| City bus | Red Vilnius body, window band and actual route and destination display. Model the 12 m rigid body and the 18 m articulated body, including a joint that bends on turns. Express and night services reuse bodies. | Solaris documents both Urbino lengths in the VVT order. The city documents its bus red. Use them as body references. A purchase quantity alone cannot assign a body to a particular trip. [Manufacturer](https://www.solarisbus.com/en/press/record-contract-for-150-solaris-buses-for-vilnius-underway-857) · [City livery reference](https://vilnius.lt/naujienos/naujieji-troleibusai-jau-atvyksta-i-vilniu-pamatykite-pirmojo-kelione) |
| Trolleybus | Start with the short Škoda 32Tr and articulated Solaris Trollino 18. Two poles, roof equipment, front profile and the bellows on the 18 m body should read from the gameplay camera. Keep livery specific to generation. | The city confirms 91 short 32Tr vehicles and passenger service by Trollino 18 on routes 2 and 7 on 28 October 2026. Routes 6 and 16 were announced as upcoming on that date. The legacy 14Tr is a dated candidate for the transition. [Short fleet](https://vilnius.lt/naujienos/naujieji-troleibusai-i-marsrutus-isvaziuos-spali-keis-senasias-skoda) · [Route evidence and photographs](https://vilnius.lt/naujienos/vilniuje-keleivius-jau-veza-pirmieji-nauji-solaris-trollino-18-troleibusai) |
| Ordinary traffic | Hatchback, sedan or liftback, estate, compact crossover, panel van and delivery truck. Include older silhouettes. Vary paint on shared geometry. | A Vilnius city analysis of 330,700 registered M1 cars on 2 July 2024 gives grey 37%, black 22%, blue 12%, white 11%, leaving about 18% other. Toyota and Volkswagen lead the city by registered count. Use this dated palette for passenger cars. Van and truck weights need separate counts. [City registration analysis](https://www.duomenugalia.lt/duomenys-apie-vilniu/vilniuje-registruotu-lengvuju-automobiliu-analize-2024-m-1-pusmetis) · [Regitra open data for refresh](https://www.regitra.lt/imone/atviri-duomenys/) |
| Ride-hailing and car sharing | A Prius-shaped liftback or Auris estate with an optional door decal makes a plausible Bolt ride. A Bolt Drive rental has a separate operator livery. Both occupy an existing passenger-car slot. | Bolt documents the optional sticker and eligible bodies. Eligibility gives examples. The district share, sticker uptake and share of moving rentals are unknown. Keep unspecified proportions out of the measured profile. [Bolt branding guide](https://bolt.eu/en-lt/driver/guide/car-branding-info/) · [Bolt Drive Lithuania](https://bolt.eu/lt-lt/drive/) |
| Emergency services | Vilnius police VW Transporter, blue-and-yellow VW Crafter ambulance and a fire engine with a tank and equipment lockers. Keep service markings legible at street zoom. Beacon state belongs to a scenario. | The police report delivery to the **county**. GMPT assigns three new ambulances to its Vilnius **branch**. The fire service documents tankers in the city. These establish appearance or presence. Dispatch rates by street and hour remain unknown. [Police](https://vilnius.policija.lrv.lt/lt/naujienos/atsinaujino-vilniaus-apskrities-policijos-automobiliu-parkas-0hR2/) · [Ambulance service](https://greitojipagalba.lt/tarnyboje-pirmieji-desimt-naujuju-specializuotu-gmp-automobiliu-siemet/) · [Fire service](https://pagd.lrv.lt/lt/naujienos/vilniaus-kogeneracineje-jegaineje-vyks-pratybos-kuriose-dalyvaus-ugniagesiu-gelbetoju-pajegos-L6q/) |

## What the harness should look for and produce

1. **Find a dated body and livery.** Look for operator fleet rosters and trip assignments, dimension drawings, front/side/rear and elevated photographs, operator, service dates and retirement notices. Look for number-display layout, axle positions, doors, roof kit and articulation. Match archived vehicle observations by date, route, direction and trip or block where IDs agree. Record unresolved and conflicting matches. Historical passenger-counter records cover equipped vehicles and can support dated examples. [JUDU passenger-counter study](ACTIVITY-DATA.md)
2. **Build once per body family.** Parameterize dimensions in metres, axle and joint positions, poles and door layout. Author a shared texture atlas with masks for body paint, window band, light emission and interchangeable operator markings. Draw the route number and headsign from the trip. Keep the GTFS map colour separate from the vehicle's paint. A city profile selects variants and dates. The generic generator produces near and distant meshes, material slots and a versioned offline asset catalogue.
3. **Keep the evidence attached.** Each field carries its source, observation date, geographic scope, terms and status. A published length is observed, a timetable count derived, an unassigned body's selection estimated, and a hand-painted texture synthetic. Preserve original acquisitions in the external cache with checksums. Link publisher photos as references. Package original artwork or images with recorded reuse terms. Record a registration palette at city scale until district counts or repeatable observations support a finer split.

## How much traffic to show

JUDU exposes measurement points and a traffic count log. Point 1 names the direction along Kalvarijų g. from Upės g. to A. Goštauto g. In the 4 December log its raw `count` is **29**, **744**, **546** for source-hour bins 03–04, 08–09 and 17–18 respectively. All three rows have `divisor=40`. Reproduce the sample by querying table 3 for IDs `61471940,61476492,61484732` and joining `measurementpoint=1` to layer 1. Retain the source hour and timestamp until the publisher's clock and divisor semantics are verified. Layer 1 supplies a monthly average and geometry in LKS-94 (EPSG:3346). The log measures passages at a point. It supplies neither queue length nor speed. [Segment layer](https://arcgis.sisp.lt/arcgis/rest/services/VIS/Traffic_Volumes/MapServer/1) · [Three source rows](https://arcgis.sisp.lt/arcgis/rest/services/VIS/Traffic_Volumes/MapServer/3/query?objectIds=61471940%2C61476492%2C61484732&outFields=*&f=pjson) · [JUDU flow and congestion layers](https://judu.lt/atviri-duomenys/)

| Situation | Simulation and rendering proposal |
|---|---|
| Moving traffic | Match detectors to a directed road and lane coverage. Combine direction-specific hourly flow with representative speed to estimate density. For example, 600 vehicles/hour at 30 km/h yields about 20 vehicles/km across the counted direction, or four on 200 m. Multiply by lanes only for per-lane measurements. Subtract separately represented transit where the counter includes it. |
| Queued traffic | When speed approaches zero, use upstream arrivals, signal discharge and available lane storage to grow or shrink a queue from the stop line. A blocked road can show a long stationary queue even with few new passages. Treat observed speed or congestion as an independent calibration source. |
| Missing data | Use a time-of-week profile from comparable measured road classes, flag it as estimated and retain its coverage. Hold back measured streets to test those estimates. A missing sensor reading stays unknown. Parked vehicles use their own occupancy estimate. |
| Rendering budget | Keep trips authoritative citywide. Sample private vehicles from the road state only inside the camera range. Reuse instances and stable seeds, reserve visible transit and near queues first, then thin distant vehicles. The existing plan starts experiments at 2,000 visible private cars. The measured frame budget determines the setting. Changing zoom or quality must preserve road density and bus delay in the simulation. Performance targets |

## First in-game check

Use the 1G run from Stotis through Žaliasis tiltas and the adjacent measured Kalvarijų approach for a weekday morning and a quiet hour. Confirm the headsign, platform side, dwell, signal queue and local count profile. At Paukščių takas in the west scene, check a bus and trolleybus side by side or in successive departures. The cached schedule serves that stop with trolleybuses 4, 16 and 18. A model-level assignment there remains estimated until matched. Review red bus, rigid trolleybus and articulated trolleybus with labels off at gameplay zoom, day and night. Test the same catalogue in both areas, the normal build/preview, a cached rebuild, and continuous-render p95 frame time against the 16.6 ms target at 1080p DPR 1. These are acceptance checks for the future moving-vehicle milestone.

## Built catalogue and reproduction

The pilot and west builds now embed version 1 of the catalogue and dated GTFS headsign examples. Open **Vehicle catalogue** in a detailed scene or add `&fleet=trollino18` to a scene URL. The preview places stationary models on the nearest eligible road, oriented to the boarding side. The selected trip supplies the sign. Model assignment, parking position, body profiles and materials are illustrative. No live service is required. The source stop uses WGS84 and the preview fits the road in the local metre frame.

The 18 entries cover five public transport bodies, seven ordinary road bodies, three branded variants and three emergency vehicles. Generation, paint and articulation are available for the relevant bodies. A stable identity selects colour and generation. Generated texture maps supply the paint finish, glazing, branding and destination displays. The original artwork uses publisher material as visual references only. The rental markings approximate the local service documented on 27 February 2023. [Vilnius launch photographs](https://madeinvilnius.lt/verslas/vilniaus-rinka/skaitytojai-vilniuje-startuoja-nauja-bolt-paslauga/) · [City profile](../configs/vilnius-vehicle-fleet.json)

Build and inspect from the repository root:

```sh
npm --prefix game run build
./city build pilot
./city build west
./city preview pilot --port 8992
# In another terminal
node --test game/tests/vehicle-fleet.test.js
node game/scripts/check-fleet.mjs --url http://127.0.0.1:8992
```

The browser check selects every model in both scenes and captures the street cameras. The isolated instancing benchmark uses the Vite development server on port 8993 and runs with `node game/scripts/bench-fleet.mjs`. Its frame timings cover visible parked estate cars on a blank background. A full moving-city budget still needs a continuous-render test with route updates, street geometry and shadows on the reference laptop. Browser evidence · Benchmark measurements

## City liveries and heritage bodies

Choose each transit body's palette from the city's named liveries. The harness resolves body, roof, crown, glazing surround and skirt separately. Record a local photograph for each finish and an additional model reference when the nose or bodywork differs. Colours are visual estimates. For a future city, identify at least the contemporary bus, trolleybus where present, and locally distinctive legacy stock from dated evidence. Preserve heritage catalogue entries with a period note even after retirement. Catalogue inclusion does not assign a vehicle to a scheduled trip.

The Vilnius 32Tr and Trollino 18 have cream lower panels, a dark window band and a red crown and sill. The 32Tr has contrasting front trim. The 14Tr reconstruction follows the recorded cream and red example with divided glazing, folding doors, raised boarding steps and rear pole-rope reels. Its printed-style sign and roof fittings distinguish it from the newer stock. The operator also documented other historical schemes. The city announced a farewell ride for 12 December 2026. A heritage demonstration represents the body and period without claiming an individual observed trip. [32Tr depot photograph](https://www.15min.lt/verslas/naujiena/autorinka/vilniuje-jau-80-nauju-troleibusu-1636-2408634) · [Trollino 18 municipal photograph](https://vilnius.lt/rest/assets/fca6018d-3e4c-4cec-a30f-f25e1d716e33) · [14Tr detail photographs](https://www.15min.lt/naujiena/aktualu/lietuva/buna-ir-taip-sename-troleibuse-keleiviai-pasijuto-it-zuikiai-pazymeti-bilieto-nebuvo-kur-56-2414122) · [Farewell announcement](https://archyvai.lrt.lt/naujienos/eismas/7/3133240/po-43-metu-vilnius-atsisveikina-su-senaisiais-skoda-14tr-troleibusais)

## Service bodies, night lighting and handling course

The patrol Transporter carries a green geometric band and bonnet lettering. The yellow Crafter has a blue checker strip, medical emblem and a high enclosed patient compartment. The Vilnius tanker uses a crew cab, tandem rear axles, white cab markings, shuttered equipment bays and a roof ladder. Each city profile records its service kit, lettering, colours and local reference. Markings and dimensions are visual reconstructions. The ordinary and Bolt Prius share a third-generation wedge body with a divided tail window, rear spoiler and high rear lamps. [Vilnius police fleet](https://vilnius.policija.lrv.lt/media/viesa/saugykla/2026/1/ou5rj_XB10s.jpg) · [GMPT fleet](https://greitojipagalba.lt/tarnyboje-pirmieji-desimt-naujuju-specializuotu-gmp-automobiliu-siemet/) · [Vilnius tanker photograph](https://www.tv3.lt/naujiena/lietuva/vilniuje-lokalizuotas-didziulis-gaisras-n1498679) · [Third-generation Prius](https://global.toyota/jp/detail/17912421)

Select **Run handling course** to drive the selected model around a dedicated test surface. Choose left or right turns, pause mid-turn or switch back to the city display. The course accelerates to 18 km/h, negotiates two 15 m radius bends, then brakes at the start line. The model uses a fixed 120 Hz low-speed bicycle calculation. Tyres roll by distance and the front wheels use different inside and outside steering angles. Articulated vehicles carry a rear section constrained by the hinge and the trailer axle. This preview covers grounded low-speed handling. Collision response, suspension, tyre slip, trolley wire tracking and city traffic dispatch remain future work.

The city clock drives the running lamps, road beam decals and the passenger cabin window artwork. Braking brightens the rear lamps. The blue lights have a separate control. Run the vehicle motion tests for both directions and the browser catalogue check for city and course views.

## Ordinary road traffic in the game

The city atlas at street zoom and the central and western 3D scenes replay ordinary cars, estates, crossovers, vans and delivery trucks. The city clock controls movement, including pause, seek and acceleration. The Road traffic switch changes vehicle visibility independently of public transport. The displayed nearby count covers the current rendering radius and budget.

The Vilnius build downloads 840 hourly records for measurement points 1–5 from 28 November through 4 December 2026. Within each detector it retains the most frequent divisor, normalizes counts by that detector's 95th percentile, then takes the median for each weekday and source hour. The scenario interprets source hour labels as local civil hours. A Friday replays the Friday profile. A later Saturday uses Saturday's samples. Other dates reuse the matching weekday. The original response stays in the external cache. The scene records the query URL, checksum, date range and row count. The public service has no verified explicit redistribution licence. [JUDU counts](https://arcgis.sisp.lt/arcgis/rest/services/VIS/Traffic_Volumes/MapServer/3)

These five detectors supply a city-level reference week. Individual road speeds, private car journeys, signal phases and queue lengths are estimates. Weekday morning and evening speed reductions are informed by Vilnius citywide rush-hour means of 20.7 and 16.8 km/h in 2025. The estimated free speed for that comparison is 35 km/h. The viewer combines congestion, passage demand and road class to estimate spacing. Approaches to mapped signals bunch and release vehicles on synthetic cycles. Traffic uses eligible directed lanes of the exported street geometry (WGS84, projected into local metres for movement), excludes designated transit lanes, and follows modelled bridge decks. The car colour palette uses the city registrations described above. Body and taxi shares are estimates. [TomTom Vilnius 2025](https://www.tomtom.com/traffic-index/city/vilnius/)

At most 64 ordinary cars are drawn within 300 m of the 3D focus. Repeated bodies share instanced geometry. The atlas draws up to 220 moving marks at street zoom. The limits govern rendering. The simulation derives a vehicle's progress from the scenario clock when it comes back into view. The build adapter is selected by the city's `road_traffic_file`. The game runs from the exported scene without requests to road data services.

Reproduce with `./city build pilot`, `./city build west --offline`, `./city build vilnius --offline`, the viewer build and `./city preview vilnius --port 8995`. Run `node game/scripts/check-road-traffic.mjs` to compare Friday 08:00 and 03:00 with the camera held fixed, verify the visibility switch and capture the bridge. Daytime bridge · Central morning · Central night

## Short buses in the historic centre

The December 15 catalogue assigns two shorter bodies before the generic deterministic draw. The input is still the packaged GTFS day in EPSG:4326. Route numbers, stop calls and block ordinals are from that day. Body assignments are estimates based on historical route evidence. Fleet substitutions, current vehicle IDs, exact build-year options and daily allocations are unavailable.

| Estimated bus assignment | Nominal dimensions in metres (length × width × height) | Basis |
|---|---|---|
| 89 • Karsan Jest Electric | 5.845 × 2.055 × 2.800 | [Vilnius announced the five vehicles for route 89 in 2019](https://vilnius.lt/naujienos/ekologiska-viesojo-transporto-revoliucija-vilniuje-pristatyti-pirmieji-lietuvoje-elektriniai-autobusai). The [Karsan e-JEST reference](https://www.karsan.com/en/electric-bus/e-jest/e-jest-specs) supplies the dimensions, 1.200 m front overhang and 0.895 m rear overhang. |
| 11 and 88 • Isuzu Citibus | 9.515 × 2.409 × 3.117 | [LRT reported the Citibus rollout on both lines in 2018](https://www.lrt.lt/naujienos/eismas/7/209981/vilniuje-i-gatves-isrieda-nauji-solaris-urbino-autobusai). The [Isuzu catalogue](https://www.isuzu.com.tr/_docs/catalogs/en/euro%202.pdf#page=10) provides representative dimensions with air conditioning and a 4.435 m wheelbase. |

The catalogue uses exterior dimensions without mirrors and the existing city-red paint as a visual estimate. All meshes and signs are procedural. The cited pages supply factual references only. No external model, image or live feed is used during playback. These three routes are the scope of this pass. Other routes still use their generic body pool unless they share the same uniquely identified block. An ordinary bus numbered 11 and a trolleybus numbered 11 are different services.

Set `estimatedRoutes` on a configured transit body. The service compiler expands a unique assignment to additional trips on that same block and mode before the network is sliced. For this snapshot, block 450 includes two trips labelled 58. These two trips inherit the small bus. Other 58 services remain unchanged. The lookup also handles the previous-day prefix. Inspect the result with the local replay. Regenerate setbacks when changing the model list even if the timetable bytes have not changed. An existing packaged scene retains the previous fleet until its manifest and setbacks are refreshed.
