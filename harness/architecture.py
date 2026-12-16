"""Compile landmark recipes into self-contained, metre-based scene geometry."""

import json
import math
import re

from shapely.geometry import Point, Polygon, shape

from .geography_osm import _coordinates, _tags, area_document


def _number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("A model coordinate must be finite.")
    return round(value, 4)


def _point(values):
    if len(values) != 3:
        raise ValueError("A model point needs three coordinates.")
    return [_number(v) for v in values]


class Model:
    """Local Y is up. Each primitive carries its own exterior material color."""

    def __init__(self):
        self.parts = []
        # What a recipe declares for the far city (harness/landmark_generic.py massing_proxy): body height and
        # roof, and the vertical elements; never written to the scene.
        self.massing = {}

    def _add(self, kind, color, **fields):
        if not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
            raise ValueError(f"Expected a six-digit material color, got {color!r}.")
        self.parts.append(dict(kind=kind, color=color, **fields))

    def box(self, center, size, color, yaw=0):
        self._add("box", color, center=_point(center), size=_point(size), yaw=_number(yaw))

    def cylinder(self, center, radius_top, radius_bottom, height, color, sides=24, yaw=0):
        self._add("cylinder", color, center=_point(center), top=_number(radius_top),
                  bottom=_number(radius_bottom), height=_number(height), sides=int(sides), yaw=_number(yaw))

    def beam(self, start, end, radius, color, sides=8):
        self._add("beam", color, start=_point(start), end=_point(end),
                  radius=_number(radius), sides=int(sides))

    def sphere(self, center, size, color, sides=16):
        self._add("sphere", color, center=_point(center), size=_point(size), sides=int(sides))

    def mesh(self, vertices, faces, color):
        vertices = [_point(vertex) for vertex in vertices]
        triangles = [[int(index) for index in face] for face in faces]
        if not triangles or any(len(face) != 3 or min(face) < 0 or max(face) >= len(vertices) for face in triangles):
            raise ValueError("A mesh must reference valid triangles.")
        self._add("mesh", color, vertices=vertices, faces=triangles)


def catalog_entries(entries, area):
    """A shared catalogue can include a landmark outside a smaller neighbouring window."""
    return [s for s in entries if "areas" not in s or area in s["areas"]]


def architecture_catalogs(config, reference):
    """Load an area's own entries and explicit hosts shared from other study windows."""
    area = config.get("id")
    primary = config.get("architecture_file")
    if primary:
        path = reference(primary)
        yield path, catalog_entries(json.loads(path.read_text()), area)
    for name, targets in config.get("architecture_imports", {}).items():
        if not isinstance(targets, list) or not targets or len(set(targets)) != len(targets):
            raise ValueError(f"Expected a non-empty list of unique architecture targets from {name}")
        path = reference(name)
        entries = [s for s in catalog_entries(json.loads(path.read_text()), area) if s["target"] in targets]
        if sorted(s["target"] for s in entries) != sorted(targets):
            raise ValueError(f"Missing or ambiguous architecture target for {area} in {name}")
        yield path, entries


def compile_architecture(context, buildings, geography):
    """Resolve recipes against stable geographic IDs before the game loads."""
    if not (context.config.get("architecture_file") or context.config.get("architecture_imports")):
        return []
    from .landmark_vilnius_estate import estonian_embassy, geniu_market, holy_spirit, traku_stables, virsuliskiu_store
    from .landmark_vilnius_courts import appeal_palace, constitutional_court, land_bank
    from .landmark_vilnius_courtyard_churches import st_george, holy_cross, vardan_chapel, nevsky_church
    from .landmark_vilnius_community_sites import czech_embassy, mada_structure, paneriai_station, parko_stadium
    from .landmark_prayer_house import prayer_house
    from .landmark_vilnius_parishes import pilaite_chapel, twin_tower_church
    from .landmark_vilnius_sports import fabijoniskes_pool, zirmunai_palace
    from .landmark_batch_ten import big_vilnius, kablys, markuciai_manor, pilaites_prayer_house, raduszkiewicz_palace
    from .landmark_grigiskes import grigiskes_footbridge
    from .landmark_rupert import rupert_centre
    from .landmark_vingis import vingis_boiler_house, vingis_hothouse, song_stage
    from .landmark_vilnius_south_churches import st_stephen, intercession
    from .landmark_bridge import bridge, pavilion
    from .landmark_manors import sapieha_palace, tuskulenai_manor, tuskulenai_officina
    from .landmark_memorial_train import memorial_train
    from .landmark_kudirka import kudirka_memorial
    from .landmark_church_clubhouse import composers_house, peter_paul
    from .landmark_cathedral import belfry, cathedral
    from .landmark_europa import europa
    from .landmark_next import gediminas, gediminas_lift_station, gediminas_palace_ruin, hotel, hotel_annex, opera
    from .landmark_road_bridges import (fit_road_deck, green_bridge, lazdynai_bridge, liubarto_bridge,
                                        mindaugas_bridge, zverynas_bridge)
    from .landmark_liepkalnis import liepkalnis_stadium, stadium_west_block
    from .landmark_interwar import pamenkalnis_villa, professors_house
    from .landmark_palaces import grand_dukes, radvila_south
    from .landmark_drama import drama_auditorium, drama_entrance
    from .landmark_justiniskes import justiniskes_market
    from .landmark_gariunai import gariunai_hall
    from .landmark_sportima import sportima, sportima_wings
    from .landmark_reviewed import bfa_arena, castellan, taxi_park
    from .landmark_domus import domus_retail, domus_office
    from .landmark_community_pitch import community_football_pitch
    from .landmark_akropolis import akropolis_arcade, akropolis_hall
    from .landmark_ozo import arena_vilnius
    from .landmark_arsenal import new_arsenal, old_arsenal
    from .landmark_central_seven import europa_mall, europa_parking, kasiulis_museum, vaidila_theatre
    from .landmark_bristol import bristol_east, small_theatre
    from .landmark_museums import court_wing, tarbut
    from .landmark_corridor import CORRIDOR_RECIPES
    from .landmark_cooperative_palaces import cooperative, lopacinski_palace, tyszkiewicz_library
    from .landmark_pilaite_market import st_joseph, mandarinas, passenger_station, market_canopy
    from .landmark_paupys import paupys_market
    from .landmark_valley import factory_cross_wing, gable_belfry, scalloped_chapel
    from .landmark_queue import QUEUE_RECIPES

    recipes = dict(sportima=sportima, sportima_wings=sportima_wings, kudirka_memorial=kudirka_memorial, europa=europa, bridge=bridge, pavilion=pavilion, cathedral=cathedral,
                   bfa_arena=bfa_arena, castellan=castellan, taxi_park=taxi_park,
                   green_bridge=green_bridge, mindaugas_bridge=mindaugas_bridge,
                   liubarto_bridge=liubarto_bridge, zverynas_bridge=zverynas_bridge,
                   belfry=belfry, gediminas=gediminas, gediminas_lift_station=gediminas_lift_station, gediminas_palace_ruin=gediminas_palace_ruin, hotel=hotel, hotel_annex=hotel_annex, opera=opera)
    recipes.update(pamenkalnis_villa=pamenkalnis_villa, professors_house=professors_house)
    recipes.update(grand_dukes=grand_dukes, radvila_south=radvila_south)
    recipes.update(drama_auditorium=drama_auditorium, drama_entrance=drama_entrance)
    recipes.update(sapieha_palace=sapieha_palace, tuskulenai_manor=tuskulenai_manor,
                   tuskulenai_officina=tuskulenai_officina)
    recipes.update(composers_house=composers_house, peter_paul=peter_paul)
    recipes.update(grigiskes_footbridge=grigiskes_footbridge, vingis_hothouse=vingis_hothouse,
                   vingis_boiler_house=vingis_boiler_house, song_stage=song_stage,
                   st_stephen=st_stephen, intercession=intercession)
    recipes["rupert_centre"] = rupert_centre
    recipes.update(pilaite_chapel=pilaite_chapel, twin_tower_church=twin_tower_church,
                   fabijoniskes_pool=fabijoniskes_pool, zirmunai_palace=zirmunai_palace)
    recipes.update(big_vilnius=big_vilnius, kablys=kablys, markuciai_manor=markuciai_manor,
                   pilaites_prayer_house=pilaites_prayer_house, raduszkiewicz_palace=raduszkiewicz_palace)
    recipes.update(appeal_palace=appeal_palace, constitutional_court=constitutional_court, land_bank=land_bank)
    recipes.update(estonian_embassy=estonian_embassy, geniu_market=geniu_market, holy_spirit=holy_spirit,
                   traku_stables=traku_stables, virsuliskiu_store=virsuliskiu_store)
    recipes.update(st_george=st_george, holy_cross=holy_cross, vardan_chapel=vardan_chapel, nevsky_church=nevsky_church,
                   czech_embassy=czech_embassy, mada_structure=mada_structure, paneriai_station=paneriai_station,
                   parko_stadium=parko_stadium)
    from .landmark_brick_gothic import bernardine_nave, casimir, st_anne
    from .landmark_vilnius_civic import data_agency, pasilaiciai, pilaite_school, school_field
    recipes.update(bernardine_nave=bernardine_nave, casimir=casimir, st_anne=st_anne,
                   data_agency=data_agency, pasilaiciai=pasilaiciai, pilaite_school=pilaite_school, school_field=school_field)
    from .landmark_dawn import antakalnis_school, divine_providence, gate_of_dawn, lazdynai_pool, pikas
    recipes.update(antakalnis_school=antakalnis_school, divine_providence=divine_providence,
                   gate_of_dawn=gate_of_dawn, lazdynai_pool=lazdynai_pool, pikas=pikas)
    from .landmark_vilnius_ozas import batoro_hall, nu_wave, ozas_centre, vingis_stand, vingis_track
    recipes.update(batoro_hall=batoro_hall, nu_wave=nu_wave, ozas_centre=ozas_centre,
                   vingis_stand=vingis_stand, vingis_track=vingis_track)
    from .landmark_vilnius_ceremonial import don_bosco, outlet_park, rasos_chapel, wedding_palace
    recipes.update(don_bosco=don_bosco, outlet_park=outlet_park,
                   rasos_chapel=rasos_chapel, wedding_palace=wedding_palace)
    from .landmark_vilnius_philharmonic import RECIPES as philharmonic_recipes
    recipes.update(philharmonic_recipes)
    recipes["prayer_house"] = prayer_house
    recipes["memorial_train"] = memorial_train
    recipes.update(new_arsenal=new_arsenal, old_arsenal=old_arsenal,
                   old_arsenal_north=old_arsenal, small_theatre=small_theatre, bristol_east=bristol_east)
    recipes.update(liepkalnis_stadium=liepkalnis_stadium, stadium_west_block=stadium_west_block)
    recipes.update(domus_retail=domus_retail, domus_office=domus_office, community_football_pitch=community_football_pitch)
    recipes.update(akropolis_arcade=akropolis_arcade, akropolis_hall=akropolis_hall)
    recipes["arena_vilnius"] = arena_vilnius
    recipes["gariunai_hall"] = gariunai_hall
    recipes["justiniskes_market"] = justiniskes_market
    from .landmark_seskine import seskine_brick_wing, seskine_market_canopy

    recipes.update(seskine_brick_wing=seskine_brick_wing, seskine_market_canopy=seskine_market_canopy)
    recipes.update(europa_mall=europa_mall, europa_parking=europa_parking,
                   kasiulis_museum=kasiulis_museum, vaidila_theatre=vaidila_theatre)
    from .landmark_batch_nine import RECIPES as batch_nine_recipes
    recipes.update(batch_nine_recipes)
    recipes.update(lazdynai_bridge=lazdynai_bridge, cooperative=cooperative, lopacinski_palace=lopacinski_palace,
                   tyszkiewicz_library=tyszkiewicz_library, st_joseph=st_joseph,
                   mandarinas=mandarinas, market_canopy=market_canopy, passenger_station=passenger_station,
                   paupys_market=paupys_market, factory_cross_wing=factory_cross_wing,
                   gable_belfry=gable_belfry, scalloped_chapel=scalloped_chapel)
    from .landmark_neris_culture import RECIPES as neris_culture_recipes
    recipes.update(neris_culture_recipes)
    from .landmark_town_hall import town_hall, repnin_chapel, zali_centre, foreign_ministry
    recipes.update(town_hall=town_hall, repnin_chapel=repnin_chapel, zali_centre=zali_centre, foreign_ministry=foreign_ministry)
    from .landmark_vilnius_batch22 import RECIPES as batch_22_recipes
    recipes.update(batch_22_recipes)
    from .landmark_vilnius_batch30 import calvary_church
    recipes.update(calvary_church=calvary_church)
    from .landmark_vilnius_batch25 import RECIPES as batch_25_recipes
    recipes.update(batch_25_recipes)
    from .landmark_vilnius_batch27 import RECIPES as batch_27_recipes
    recipes.update(batch_27_recipes)
    from .landmark_vilnius_batch31 import RECIPES as batch_31_recipes
    recipes.update(batch_31_recipes)
    from .landmark_vilnius_batch29 import RECIPES as batch_29_recipes
    recipes.update(batch_29_recipes)
    from .landmark_vilnius_batch26 import RECIPES as batch_26_recipes
    recipes.update(batch_26_recipes)
    from .landmark_pohulanka import airport_lift, necktie_bridge, old_theatre, rasu_apostolic, voke_platform
    recipes.update(airport_lift=airport_lift, necktie_bridge=necktie_bridge, old_theatre=old_theatre,
                   rasu_apostolic=rasu_apostolic, voke_platform=voke_platform)
    from .landmark_vilnius_calvary import arts_printing_house, calvary_second, faustina_house, gimbutiene_bridge, printing_link
    recipes.update(arts_printing_house=arts_printing_house, calvary_second=calvary_second, faustina_house=faustina_house,
                   gimbutiene_bridge=gimbutiene_bridge, printing_link=printing_link)
    from .landmark_unfinished import unfinished_centre
    recipes["unfinished_centre"] = unfinished_centre
    from .landmark_halls import air_dome, clock_office, factory_hall
    recipes.update(air_dome=air_dome, clock_office=clock_office, factory_hall=factory_hall)
    from .landmark_perimeter import glazed_highrise, panel_point_block, perimeter_bays
    recipes.update(glazed_highrise=glazed_highrise, panel_point_block=panel_point_block,
                   perimeter_bays=perimeter_bays)
    from .landmark_facades import diagonal_office, panel_hotel
    recipes.update(diagonal_office=diagonal_office, panel_hotel=panel_hotel)
    from .landmark_business_stadium import business_central, business_office, stadium_square
    recipes.update(business_central=business_central, business_office=business_office, stadium_square=stadium_square)
    from .landmark_vilnius_wayside import sorrows_chapel, euphrosyne, vingis_cable_bridge
    recipes.update(sorrows_chapel=sorrows_chapel, euphrosyne=euphrosyne, vingis_cable_bridge=vingis_cable_bridge)
    recipes.update(QUEUE_RECIPES)
    recipes.update(CORRIDOR_RECIPES)
    recipes.update(court_wing=court_wing, tarbut=tarbut)
    from .landmark_vilnius_teresa import (
        agricultural_data_centre, banginis_retail, communications_bridge, grigiskes_dam,
        pavilnys_church, raguva_footbridge, st_teresa,
    )
    recipes.update(agricultural_data_centre=agricultural_data_centre, banginis_retail=banginis_retail,
                   communications_bridge=communications_bridge, grigiskes_dam=grigiskes_dam,
                   pavilnys_church=pavilnys_church, raguva_footbridge=raguva_footbridge, st_teresa=st_teresa)
    from .landmark_kalnu_park import dainu_choir_stand
    recipes["dainu_choir_stand"] = dainu_choir_stand
    from .landmark_river_approaches import white_mansion, district_offices
    recipes.update(white_mansion=white_mansion, district_offices=district_offices)
    from .landmark_gerosios import velga_tower, velga_wing
    recipes.update(velga_tower=velga_tower, velga_wing=velga_wing)
    from .landmark_west_estates import karoliniskes_clinic, press_palace
    recipes.update(karoliniskes_clinic=karoliniskes_clinic, press_palace=press_palace)
    from .landmark_station_park import panorama_station_hotel, national_culture_centre
    recipes.update(panorama_station_hotel=panorama_station_hotel, national_culture_centre=national_culture_centre)
    from .landmark_verkiai_manor import RECIPES as verkiai_recipes
    from .landmark_mkic import RECIPES as library_recipes
    recipes.update(verkiai_recipes)
    recipes.update(library_recipes)
    from .landmark_antaviliai import antaviliai_chapel
    from .landmark_silo import silo_church
    recipes.update(silo_church=silo_church)
    from .landmark_uzusienis import uzusienis_chapel
    from .landmark_naujaneriai import kryziokai_manor
    recipes.update(antaviliai_chapel=antaviliai_chapel, uzusienis_chapel=uzusienis_chapel,
                   kryziokai_manor=kryziokai_manor)
    from .landmark_voke_palace import voke_palace
    recipes.update(voke_palace=voke_palace)
    from .landmark_ribbon import ribbon_block
    recipes["ribbon_block"] = ribbon_block
    from .landmark_generic import domed_drum, tiered_tower
    recipes.update(tiered_tower=tiered_tower, domed_drum=domed_drum)  # generic, all parameters from `params`
    from .landmark_heritage import heritage_block
    recipes["heritage_block"] = heritage_block  # generic, all parameters from `params`
    from .landmark_hotel import street_hotel
    recipes["street_hotel"] = street_hotel
    from .landmark_measured import measured_massing
    recipes["measured_massing"] = measured_massing  # generic, all parameters from `params`
    from .landmark_construction import construction_site
    recipes["construction_site"] = construction_site  # generic, all parameters from `params`
    from .landmark_retail import retail_store
    recipes["retail_store"] = retail_store  # generic, all parameters from the retail profile (harness/retail.py)
    from .landmark_kalvariju import RECIPES as kalvariju_recipes
    recipes.update(kalvariju_recipes)
    features = {f["id"]: f for layer in (buildings, geography) for f in layer["features"]}
    _, south, _, north = context.bbox
    metres_lon = 111320 * math.cos(math.radians((south + north) / 2))
    result = []
    targets = set()
    osm = None
    catalogs = architecture_catalogs(context.config, context.reference)
    for spec in (entry for _, entries in catalogs for entry in entries):
        target = spec["target"]
        if target in targets or target not in features:
            raise ValueError(f"Expected exactly one mapped object for landmark target {target}.")
        targets.add(target)
        feature = features[target]
        footprint = shape(feature["geometry"])
        point_model = footprint.geom_type == "Point" and feature["properties"].get("kind") == "memorial"
        if not point_model and footprint.geom_type != "Polygon":
            raise ValueError(f"Expected one polygon for landmark {target}.")
        lon, lat = footprint.centroid.coords[0]

        def local(coords):
            return [[(x - lon) * metres_lon, (lat - y) * 111132] for x, y in coords]

        ring = local(footprint.coords if point_model else footprint.exterior.coords)
        x, z = zip(*ring)
        frame = dict(ring=ring, width=max(x) - min(x), depth=max(z) - min(z),
                     id=target, height=feature["properties"].get("height_m", 0),
                     floors=feature["properties"].get("floors"))
        frame["courtyards"] = [] if point_model else [local(hole.coords) for hole in footprint.interiors]
        if not point_model and footprint.interiors:
            frame["interior_rings"] = [local(hole.coords) for hole in footprint.interiors]
        frame["anchors"] = {name: local([coords])[0] for name, coords in spec.get("anchors", {}).items()}
        if "params" in spec:
            frame["params"] = spec["params"]
        if spec.get("mapped_paths"):
            frame["mapped_paths"] = {}
            for name, feature_id in spec["mapped_paths"].items():
                path = features.get(feature_id)
                if (not path or path["geometry"]["type"] != "LineString"
                        or path["properties"].get("kind") != "path"
                        or not footprint.buffer(.00008).covers(shape(path["geometry"]))):
                    raise ValueError(f"Mapped building access path does not match {target}: {feature_id}")
                path["properties"]["architecture_target"] = target
                frame["mapped_paths"][name] = local(path["geometry"]["coordinates"])
        if deck_axis := feature["properties"].get("deck_axis"):
            frame["line"] = local(deck_axis)
            frame["deck_lift_m"] = feature["properties"].get("deck_lift_m", 0)
            frame["carriageway_width_m"] = feature["properties"]["carriageway_width_m"]
        if spec["recipe"] in {"green_bridge", "mindaugas_bridge", "liubarto_bridge", "zverynas_bridge"}:
            def geographic(point):
                return [lon + point[0] / metres_lon, lat - point[1] / 111132]

            fit_road_deck(frame, feature, geography["features"], local, geographic)
        frame["part_rings"], frame["part_attributes"] = {}, {}
        for name, way_id in spec.get("osm_building_parts", {}).items():
            if osm is None:
                osm = area_document(context)
            nodes, ways, _ = osm
            way = ways.get(str(way_id))
            if way is None or _tags(way).get("building:part", "no") == "no":
                raise ValueError(f"Missing OSM building part {way_id} for {target}.")
            coords = _coordinates(way, nodes)
            if len(coords) < 4 or coords[0] != coords[-1]:
                raise ValueError(f"Expected a closed ring for OSM building part {way_id}.")
            part = Polygon(coords)
            overlap = spec.get("osm_part_minimum_overlap", .9)
            if (not .8 <= overlap <= 1 or not part.is_valid or part.area == 0 or
                    part.intersection(footprint).area < overlap * part.area):
                raise ValueError(f"OSM building part {way_id} does not match {target}.")
            frame["part_rings"][name] = local(coords)
            frame["part_attributes"][name] = _tags(way)
        centerline = spec.get("centerline")
        if centerline:
            line = features.get(centerline)
            if not line or line["geometry"]["type"] != "LineString":
                raise ValueError(f"Missing deck alignment for {target}.")
            frame["line"] = local(line["geometry"]["coordinates"])
        model = Model()
        if access := spec.get("roof_access"):
            for ramp in [access, *access.get("other_ramps", [])]:
                drive = features.get(ramp["feature"])
                if not drive or drive["geometry"]["type"] != "LineString":
                    raise ValueError(f"Missing roof access line for {target}.")
                descending = ramp.get("descending", False)
                endpoint = drive["geometry"]["coordinates"][0 if descending else -1]
                if footprint.distance(Point(endpoint)) > 0.00001:
                    raise ValueError(f"Roof access does not meet {target}.")
                attrs = dict(target=target, origin=[lon, lat], height_m=access["height_m"])
                drive["properties"]["roof_access"] = dict(attrs, descending=True) if descending else attrs
            frame["roof_aisles"] = []
            for aisle_id in access.get("aisles", []):
                aisle = features.get(aisle_id)
                if not aisle or aisle["geometry"]["type"] != "LineString" or not footprint.buffer(1e-7).covers(shape(aisle["geometry"])):
                    raise ValueError(f"Roof parking aisle outside {target}: {aisle_id}")
                aisle["properties"]["roof_access"] = dict(attrs, level=True)
                frame["roof_aisles"].append(local(aisle["geometry"]["coordinates"]))
        recipes[spec["recipe"]](model, frame)
        if not model.parts:
            raise ValueError(f"Empty landmark model for {target}.")
        result.append(dict(target=target, origin=[round(lon, 10), round(lat, 10)],
                           name=spec.get("name") or feature["properties"].get("name"),
                           parts=model.parts, evidence=spec["evidence"], sources=spec["sources"]))
        if anchor := spec.get("ground_anchor"):
            result[-1]["ground_anchor"] = dict(location=anchor["location"], offset_m=_number(anchor["offset_m"]))
    return result
