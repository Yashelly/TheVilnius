"""The area build (`./city build <area>`) as registered stages (docs/TILE-PIPELINE.md 2.1, 3.6).

Each stage wraps the same functions, in the same order, as the single sequence `cli.build()` ran before; the built
scene is byte-identical. Slots are the scene's top-level keys; names starting with `_` are intermediates that are
never written to the scene. A stage that hands the whole scene to a legacy function reads and writes ALL; the
manifest records which slots it actually changed, so later work can narrow the declaration.
"""

import json
from pathlib import Path

from .stages import ALL, Pipeline

AREA = Pipeline("area")
stage = AREA.stage

# The slots stages hand to each other (besides the scene keys).
INTERMEDIATES = ("_surface", "_geo_metrics", "_building_metrics", "_hydro", "_water_refs", "_cover_metrics",
                 "_vegetation_metrics", "_vegetation_sources", "_assembled_urls")
COVER_FALLBACK_FIELDS = ("required_cover_ids", "cover_fallback_eligible_ids", "cover_preflight",
                         "missing_cover_relations", "cover_fallback_relations", "used_cover_fallback",
                         "cover_fallback_record", "cover_fallback_source")


@stage("cover-fallback", version=1, context_fields=COVER_FALLBACK_FIELDS)
def cover_fallback(context, s, args):
    if args.offline:
        from .refresh_land_cover import prepare_context_fallback
        prepare_context_fallback(context, getattr(args, "cover_fallback", None), getattr(args, "cover_missing", None))


@stage("surface", version=1, writes=("_surface",))
def surface(context, s, args):
    s["_surface"] = None
    if context.config.get("building_source", "grpk") == "osm" and context.config.get("terrain_source") != "skadi":
        from .geography_lidar import lidar_surface
        s["_surface"] = lidar_surface(context)


@stage("geography", version=1, reads=("_surface",), writes=("geography", "terrain", "_geo_metrics"),
       attributes={"geography": ("Observed", "OpenStreetMap and municipal layers"),
                   "terrain": ("Derived", "LiDAR or Skadi elevation lattice")})
def geography(context, s, args):
    from .geography import build_geography
    source = context.config.get("building_source", "grpk")
    if source == "osm":
        s["geography"], s["terrain"], s["_geo_metrics"] = build_geography(context, s["_surface"])
    elif source == "grpk":
        s["geography"], s["terrain"], s["_geo_metrics"] = build_geography(context)
    else:
        raise ValueError(f"Unknown building source: {source}")


@stage("buildings", version=1, reads=("_surface",), writes=("buildings", "_building_metrics"),
       attributes={"height_m": ("per feature", "height_status and height_method on each building")})
def buildings(context, s, args):
    if context.config.get("building_source", "grpk") == "osm":
        from .osm_footprints import build_osm_footprints
        s["buildings"], s["_building_metrics"] = build_osm_footprints(context, s["_surface"])
    else:
        from .buildings import build_buildings
        s["buildings"], s["_building_metrics"] = build_buildings(context)


# Trolleybus wires (harness/trolley_wires.py, docs/TROLLEYBUS-WIRES.md): the OSM tag (Observed) and the timetable
# feed's trolleybus shapes (Derived) decide which ways carry wires and in which directions; the continuity check
# reports, per route shape, the share inside the area that runs under wires of its direction. Before
# terrain-crossings, which reads the wire clearance. A city enables it with a `trolley_wires` object.
@stage("trolley-wires", version=1, reads=("geography", "_geo_metrics"), writes=("geography", "_geo_metrics"),
       attributes={"trolleyWire": ("Observed or Derived", "trolleyWireEvidence on each way")})
def trolley_wires(context, s, args):
    if context.config.get("trolley_wires") is None or not context.config.get("live_transit_inventory"):
        return
    from .trolley_wires import area_wires
    record, source = area_wires(context, s["geography"]["features"], args)
    s["_geo_metrics"]["trolleyWires"] = record
    s["_geo_metrics"]["sources"].append(source)


# Swept path of buses and trolleybuses (harness/transit_sweep.py, docs/TRANSIT-SWEEP.md): ways and junction turns
# that the matched transit shapes use. Enabled with `transit_sweep.matched_shapes` (a `./city transit-match` output).
@stage("transit-sweep", version=1, reads=("geography", "buildings", "_geo_metrics"), writes=("geography", "_geo_metrics"),
       attributes={"width": ("Estimated where swept", "widthStatus 'swept' and widthEvidence on each widened way"),
                   "transitTurn": ("Derived", "turn radius and swept width at junctions transit turns through")})
def transit_sweep(context, s, args):
    rules = context.config.get("transit_sweep")
    if rules is None or not (context.config.get("transit_match_city") or rules.get("matched_shapes")):
        return
    from .transit_sweep import area_sweep
    s["_geo_metrics"]["transitSweep"] = area_sweep(context, s["geography"]["features"], rules,
                                                   s["buildings"]["features"], args)


# Signal supports (harness/signal_supports.py, docs/SIGNAL-SUPPORTS.md): one support per surveyed pole, with
# the heads mounted on it; derived from the heads where the supports layer has no record.
@stage("signal-supports", version=1, reads=("geography", "_geo_metrics"), writes=("geography", "_geo_metrics"),
       attributes={"signalSupport": ("Observed or Derived", "evidence and position on each support")})
def signal_supports(context, s, args):
    if not context.config.get("traffic_controls_file"):
        return
    spec = json.loads(context.reference(context.config["traffic_controls_file"]).read_text())
    if not spec.get("signal_supports"):
        return
    from shapely.geometry import box
    from .signal_supports import mount_signals, municipal_supports
    supports, arms, inventory = municipal_supports(context, box(*context.bbox).buffer(0.0007), spec)
    report = mount_signals(s["geography"]["features"], supports, arms, spec.get("signal_support_rules"),
                           source=spec["signal_supports"])
    s["_geo_metrics"]["signalSupports"] = dict(inventory=inventory, **report)
    if inventory.get("availability") == "available":
        s["_geo_metrics"]["sources"].append(dict(name="Municipal signal supports and arms", url=spec["signal_supports"],
                                                 license=spec["signal_support_terms"], tier="local",
                                                 release_review=True))


# Ground under bridges (cli/bridges-tunnels, harness/terrain_crossings.py, derived): lowers crossed ways to their
# clearance. Off by default (Viktoryia, 2026-12-11): it digs where lidar shows flat ground and a raised real deck,
# and steepens ways at interchanges. A city or area enables it with `"terrain_crossings": true`; the environment
# switch CITY_TERRAIN_CROSSINGS=0 can only turn it off and is not a recorded stage dependency.
@stage("terrain-crossings", version=1, reads=("terrain", "geography", "buildings", "_geo_metrics"),
       writes=("terrain", "_geo_metrics"))
def terrain_crossings(context, s, args):
    import os
    from .terrain_crossings import correct as correct_crossings
    terrain, crossings = correct_crossings(s["terrain"], s["geography"]["features"] + s["buildings"]["features"],
                                           enabled=context.config.get("terrain_crossings", False)
                                           and os.environ.get("CITY_TERRAIN_CROSSINGS") != "0")
    s["terrain"] = terrain
    s["_geo_metrics"]["terrainCrossings"] = crossings


@stage("sports", version=1, reads=("geography", "terrain"), writes=("geography", "terrain"))
def sports(context, s, args):
    from .sports_terrain import grade_sports_surfaces
    grade_sports_surfaces(context, s["geography"], s["terrain"])


@stage("hydrography", version=1, reads=("geography", "terrain"), writes=("_hydro", "_water_refs", "geography", "terrain"))
def hydrography(context, s, args):
    from shapely.geometry import box
    from .hydrography import join_surface, surface_levels, water_layer
    geography = s["geography"]
    hydro = water_layer(geography["features"])
    water_refs = []
    if hydro["features"]:
        if context.config.get("water_file"):
            from .vilnius_water import enrich
            water_refs = enrich(context, hydro, box(*context.bbox))
        surface_levels(hydro, s["terrain"])
        if water_model := context.config.get("atlas_join", {}).get("water_surface"):
            hydro = join_surface(hydro, water_model)
        for f in geography["features"]:
            if f["properties"]["kind"] == "water":
                f["properties"]["hydroSurface"] = True
    s["_hydro"], s["_water_refs"] = hydro, water_refs


@stage("land-cover", version=1, reads=("buildings", "geography"), writes=("land_cover", "_cover_metrics"),
       context_fields=("used_cover_fallback", "required_cover_ids", "cover_fallback_eligible_ids",
                       "missing_cover_relations", "cover_preflight"))
def land_cover(context, s, args):
    from .land_cover import build_land_cover
    cover, s["_cover_metrics"] = build_land_cover(context, s["buildings"], s["geography"])
    if getattr(context, "used_cover_fallback", set()):
        record = context.cover_fallback_record
        context.records[record["key"]] = record
    if overlay_file := context.config.get("geographic_overlays_file"):
        overlay = json.loads(context.reference(overlay_file).read_text())
        for feature in overlay.get("features", []):
            properties = feature.get("properties", {})
            kind = properties.get("parcelCover")
            if not kind:
                continue
            cover["features"].append({**feature, "properties": {**properties, "cover": kind}})
            hole_cover = properties.get("parcelHoleCover")
            geometry = feature.get("geometry", {})
            if hole_cover and geometry.get("type") == "Polygon":
                for index, ring in enumerate(geometry["coordinates"][1:]):
                    cover["features"].append({
                        "type": "Feature", "id": f"{feature['id']}-hole-{index}",
                        "geometry": {"type": "Polygon", "coordinates": [ring]},
                        "properties": {**properties, "cover": hole_cover},
                    })
    s["land_cover"] = cover


@stage("vegetation", version=1, reads=("geography", "buildings", "land_cover"),
       writes=("vegetation", "_vegetation_metrics", "_vegetation_sources"))
def vegetation(context, s, args):
    from .vegetation import build_vegetation
    s["vegetation"], s["_vegetation_metrics"], s["_vegetation_sources"] = build_vegetation(
        context, s["geography"], s["buildings"], s["land_cover"])


@stage("assemble", version=1,
       reads=("_building_metrics", "_geo_metrics", "_vegetation_sources", "_water_refs", "_cover_metrics",
              "_vegetation_metrics", "terrain"),
       writes=("version", "title", "bbox", "sources", "metrics", "landmarks", "terrain", "terrain_detail_normal",
               "terrain_detail_height", "_assembled_urls", "_building_metrics", "_geo_metrics",
               "_vegetation_sources", "_water_refs", "_cover_metrics", "_vegetation_metrics"))
def assemble(context, s, args):
    config = context.config
    metrics, geo_metrics = s.pop("_building_metrics"), s.pop("_geo_metrics")
    references = metrics.pop("sources") + geo_metrics.pop("sources") + s.pop("_vegetation_sources") + s.pop("_water_refs")
    from .terrain_texture import sources_for_bounds
    references.extend(sources_for_bounds(context.bbox))
    if config.get("land_cover_source") == "vilnius-mowing":
        from .vilnius_lawns import MOWING_SOURCE
        references.append(MOWING_SOURCE)
    sources = {entry["url"]: entry for entry in references}
    s["version"], s["title"], s["bbox"] = 1, config["title"], config["bbox"]
    s["sources"] = list(sources.values())
    s["metrics"] = {"buildings": metrics, "geography": geo_metrics, "land_cover": s.pop("_cover_metrics"),
                    "vegetation": s.pop("_vegetation_metrics")}
    s["landmarks"] = config.get("landmarks", [])
    s["_assembled_urls"] = list(sources)
    terrain = s["terrain"]
    if detail_normal := terrain.pop("detail_normal", None):
        s["terrain_detail_normal"] = detail_normal
    if detail_height := terrain.pop("detail_height", None):
        s["terrain_detail_height"] = detail_height


@stage("fountains", version=1, reads=(ALL,), writes=(ALL,))
def fountains(context, s, args):
    catalog = getattr(args, "fountain_catalog", None)
    if context.config.get("fountains_file") or catalog:
        from .fountains import compile_fountains
        scene = s.scene()
        compile_fountains(context, scene, catalog)
        s.absorb(scene)


@stage("water-scene", version=1, reads=("_hydro", "metrics"),
       writes=("_hydro", "hydrography", "water_views", "metrics"))
def water_scene(context, s, args):
    from .hydrography import coverage
    hydro = s.pop("_hydro")
    if hydro["features"]:
        s["hydrography"] = hydro
        if context.config.get("water_views"):
            s["water_views"] = context.config["water_views"]
        s["metrics"]["hydrography"] = coverage(hydro)


@stage("lighting", version=1, reads=("geography", "hydrography", "buildings", "_assembled_urls", "metrics", "sources"),
       writes=("street_lighting", "clock", "metrics", "sources"))
def lighting(context, s, args):
    config = context.config
    if config.get("street_lighting_file"):
        from .street_lighting import coverage, lighting_data
        lamps, gaps, refs, s["clock"] = lighting_data(context)
        from .lighting_footprints import resolve_building_mounts, resolve_near_bridge_mounts
        if margins := config.get("bridge_lighting_margins_m"):
            resolve_near_bridge_mounts(lamps, s["geography"]["features"],
                                       s.get("hydrography", {}).get("features", []), margins)
        resolve_building_mounts(lamps, s["buildings"]["features"])
        s["street_lighting"] = dict(type="FeatureCollection", version=1, features=lamps)
        s["metrics"]["street_lighting"] = coverage(lamps, gaps)
        known = set(s["_assembled_urls"])
        s["sources"].extend(ref for ref in refs if ref["url"] not in known)


# Spans holding the trolleybus wires: lamp columns reviewed by the lighting stage, facade rosettes where facades
# stand close to both kerbs, otherwise estimated poles; ends on a deck or at a footprint stay unresolved.
@stage("wire-spans", version=1, reads=("geography", "buildings", "street_lighting", "metrics"),
       writes=("geography", "metrics"))
def wire_spans(context, s, args):
    if context.config.get("trolley_wires") is None or "trolleyWires" not in s["metrics"]["geography"]:
        return
    from .trolley_wires import build_spans
    rules = dict(context.config.get("trolley_wires") or {})
    if rules.get("spans_file"):
        # The city's mounting distances (configs/<city>.json `trolley_wire_spans`), not the stage's defaults.
        city = json.loads(context.reference(rules["spans_file"]).read_text())
        rules |= {k: v for k, v in city.get("trolley_wire_spans", {}).items() if k != "note"}
    s["metrics"]["geography"]["trolleyWires"]["anchors"] = build_spans(
        s["geography"]["features"], (s.get("street_lighting") or {}).get("features", []),
        s["buildings"]["features"], context.bbox, rules)


@stage("advertising", version=1, reads=("geography", "buildings", "_assembled_urls", "metrics", "sources"),
       writes=("geography", "outdoor_advertising", "metrics", "sources"))
def advertising(context, s, args):
    if context.config.get("outdoor_advertising_file"):
        from .outdoor_advertising import advertising_coverage, advertising_data, assign_shelter_creatives, creative_catalog
        catalog = creative_catalog(context)
        assign_shelter_creatives(s["geography"]["features"], catalog)
        ads, refs = advertising_data(context, s["geography"]["features"], s["buildings"]["features"], catalog=catalog)
        s["outdoor_advertising"] = ads
        s["metrics"]["outdoor_advertising"] = advertising_coverage(ads["features"])
        known = set(s["_assembled_urls"])
        s["sources"].extend(ref for ref in refs if ref["url"] not in known)


@stage("architecture", version=1, reads=(ALL,), writes=(ALL,))
def architecture(context, s, args):
    from .architecture import compile_architecture
    from .streetscape import compile_streetscapes
    config = context.config
    scene = s.scene()
    models = compile_architecture(context, scene["buildings"], scene["geography"])
    if "monuments" in config:
        from .monuments import compile_monuments
        public_art, scene["monument_views"], scene["metrics"]["monuments"] = compile_monuments(
            config, scene["geography"], scene["buildings"])
        models.extend(public_art)
    models.extend(compile_streetscapes(context, scene["buildings"]))
    if profile := config.get("fuel_stations_file") or getattr(args, "fuel_profile", None):
        from .fuel_stations import compile_stations, load_catalog
        compile_stations(scene, *load_catalog(context.reference(profile)), models)
    if signs := config.get("business_signs"):
        # A sample of business signs (harness/business_signs.py): named premises from the OSM extract, drawn with the
        # architecture parts the scene already has. Only an area that asks for it gets it.
        from .business_signs import compile_signs, read_premises
        inventory = json.loads(context.reference(signs["inventory"]).read_text())
        osm = context.fetch(inventory["sources"]["osm"]["key"], inventory["sources"]["osm"]["url"])
        profile_signs = json.loads(context.reference(signs["file"]).read_text())
        from .building_fabric import fabric_preview
        from .business_signs import read_way_names
        from .retail import retail_signs
        compile_signs(scene, read_premises(osm, scene["bbox"]), profile_signs, bool(signs.get("names")), models,
                      inventory.get("osm_snapshot"), fabric_of=fabric_preview(context),
                      form=signs.get("form", "city"), streets=signs.get("streets"), tiers=tuple(signs.get("tiers", (1, 2))),
                      way_names=read_way_names(osm, scene["bbox"]),
                      tier2_style=signs.get("tier2_style", "fascia"),
                      retail=retail_signs(json.loads(context.reference(signs["retail_file"]).read_text())) if signs.get("retail_file") else None,
                      verified_only=bool(signs.get("verified_only")))
    if models:
        scene["architecture"] = models
        if len({model["target"] for model in models}) != len(models):
            raise ValueError("A feature can have only one architectural treatment.")
    s.absorb(scene)


@stage("fabric", version=1, reads=("buildings", "architecture", "metrics"), writes=("buildings", "metrics"),
       attributes={"fabric.family": ("Derived", "building_fabric.family_for rules"),
                   "fabric.roof": ("Derived", "mapped roof:shape, else the family default"),
                   "fabric.context": ("Synthetic", "illustrative district context zones")})
def fabric(context, s, args):
    from .building_fabric import assign_fabric
    s["metrics"]["buildings"]["fabric_families"] = assign_fabric(context, s["buildings"], s.get("architecture", []))


@stage("education", version=1, reads=(ALL,), writes=(ALL,))
def education(context, s, args):
    from .education import compile_education
    scene = s.scene()
    compile_education(context, scene, scene.get("architecture", []), getattr(args, "education_profile", None))
    s.absorb(scene)


@stage("activity", version=3, reads=("buildings", "sources", "architecture", "business_signs", "metrics", "clock"),
       code_modules=("city_classify",),
       writes=("buildings", "sources", "architecture", "metrics", "window_profiles", "clock"),
       attributes={"fabric.residentialReview": ("Derived", "Photographic review and unique registered apartment use"),
                   "fabric.modernReview": ("Synthetic", "Illustrative design based on recorded completion, use and storeys")})
def activity(context, s, args):
    from .building_activity import compile_activity
    filename, finishes = compile_activity(context, s)
    if filename and not getattr(args, "defer_modern_residential", False):
        from .modern_residential import load_profile, refine_apartments
        refine_apartments(s, load_profile(context, filename, finishes), context.config)


@stage("views", version=1, reads=("geography",), writes=("street_views", "road_views", "atlas_join", "vehicleFleet"))
def views(context, s, args):
    config = context.config
    if config.get("street_views"):
        s["street_views"] = config["street_views"]
    if config.get("road_views"):
        s["road_views"] = config["road_views"]
    if config.get("atlas_join"):
        s["atlas_join"] = config["atlas_join"]
    if config.get("vehicle_fleet_file"):
        from .vehicle_fleet import compile_fleet
        s["vehicleFleet"] = compile_fleet(context, s["geography"])


@stage("validate", version=1, reads=(ALL,))
def validate(context, s, args):
    from .cli import validate_scene
    validate_scene(s.scene())


# Both write files beside the scene (traffic-network-<hash>.json, transit files), so they always run.
@stage("traffic", version=1, reads=("geography",), writes=("roadTraffic", "trafficNetwork"), cache=False)
def traffic(context, s, args):
    if context.config.get("road_traffic_file"):
        from .road_traffic import compile_traffic
        from .street_atlas import store
        from .traffic_network import area_network
        s["roadTraffic"] = compile_traffic(context)
        network = area_network(context, s["geography"]["features"])
        reference = store(output_directory(context, args), "traffic-network", network)
        s["trafficNetwork"] = dict(**reference, version=1, stats=network["stats"], coverage=network["coverage"])


@stage("transit", version=1, reads=(ALL,), writes=(ALL,), cache=False)
def transit(context, s, args):
    if context.config.get("live_transit_inventory"):
        from .live_transit import write_service
        from .transit_setbacks import derive as derive_setbacks
        directory = output_directory(context, args)
        scene = s.scene()
        # The vehicles follow the matched shapes (docs/TRANSIT-MATCH.md) where the area names its city.
        from .transit_match import match_timetable
        scene["liveTransit"] = match_timetable(context, args, directory, write_service(context, directory))
        if setbacks := derive_setbacks(directory, scene):
            scene["transitSetbacks"] = setbacks
        s.absorb(scene)


@stage("daylight-experience", version=1, reads=(ALL,), writes=(ALL,))
def daylight_experience(context, s, args):
    from .daylight import attach_daylight
    from .experience import derive as derive_experience, validate as validate_experience
    scene = s.scene()
    attach_daylight(context, scene)
    # Home view, camera bounds, zoom range and opening hour for the game (harness/experience.py).
    scene["experience"] = derive_experience(scene, context.config.get("experience"))
    for warning in validate_experience(scene["experience"], scene):
        print(f"experience: {warning}", flush=True)
    s.absorb(scene)


def output_directory(context, args):
    return Path(args.output).resolve() / context.config["id"]


def scene_of(state):
    return {k: v for k, v in state.items() if not k.startswith("_")}
