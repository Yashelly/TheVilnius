"""Building identity, premises and lighting inputs for a dated offline scene."""
from collections import Counter
import csv
import datetime
import json
import pickle
from functools import lru_cache
from zipfile import ZipFile

from shapely import STRtree, make_valid
from shapely.geometry import Point, Polygon, shape

from .geography_osm import OSM_API, _area_from_relation, _coordinates, _tags, bbox_key
from xml.etree import ElementTree as ET

USES = {
    "residential": "apartments residential house detached semidetached_house terrace dormitory bungalow",
    "office": "office offices",
    "retail": "retail supermarket kiosk mall",
    "industrial": "industrial warehouse factory",
    "public": "school hospital clinic university college kindergarten civic public government church chapel cathedral",
    "hotel": "hotel hostel guest_house",
    "service": "garage garages shed roof carport service transformer_tower",
    "mixed": "mixed mixed_use",
}
USE_FOR = {tag: category for category, tags in USES.items() for tag in tags.split()}
REGISTRY = "https://data.gov.lt/datasets/1351/"
RAW = "https://www.registrucentras.lt/aduomenys/?byla="


def building_tags(tags):
    return {key: value for key, value in tags.items() if key in {
        "name", "name:en", "level", "building", "building:use", "disused", "abandoned", "construction",
        "opening_hours", "addr:street", "addr:place", "addr:housenumber", "office", "amenity", "shop", "tourism"
    } or key in {"abandoned:building", "disused:building", "demolished:building"}}


def standing_building(tags):
    if tags.get("building") == "no" or any(tags.get(k) not in (None, "no") for k in ("demolished:building", "razed:building")):
        return None
    return next((tags[k] for k in ("building", "abandoned:building", "disused:building")
                 if tags.get(k) not in (None, "no")), None)


def mapped_use(raw):
    categories = {USE_FOR.get(part.strip(), "unknown") for part in (raw or "").split(";")}
    if "unknown" in categories:
        return "unknown"
    return categories.pop() if len(categories) == 1 else "mixed"


def osm_activity_records(path, snapshot):
    root = ET.parse(path).getroot()
    nodes = {e.get("id"): (float(e.get("lon")), float(e.get("lat"))) for e in root.iterfind("node")}
    ways = {e.get("id"): e for e in root.iterfind("way")}
    for element in root:
        kind, key = element.tag, element.get("id")
        tags = _tags(element)
        if kind not in {"node", "way", "relation"} or standing_building(tags):
            continue
        url = f"https://www.openstreetmap.org/{kind}/{key}"
        date = (element.get("timestamp") or snapshot)[:10]
        addr, unit = address(tags), premise(tags, url, date)
        if not (addr or unit):
            continue
        if kind == "node":
            geometry = Point(nodes[key])
        elif kind == "way":
            coords = _coordinates(element, nodes)
            if len(coords) < 4 or coords[0] != coords[-1]:
                continue
            geometry = make_valid(Polygon(coords))
        elif tags.get("type") == "multipolygon" and all(
                m.get("ref") in ways for m in element.findall("member") if m.get("type") == "way"):
            try:
                geometry = _area_from_relation(element, ways, nodes)
            except ValueError:
                continue
        else:
            continue
        if not geometry.is_empty:
            yield geometry, addr, unit, url, date


def condition(tags):
    for key, state in (("abandoned", "abandoned"), ("disused", "unused")):
        if tags.get(key) == "yes" or tags.get(key + ":building") not in {None, "no"} or tags.get("building") == key:
            return state
    return {"ruins": "ruined", "construction": "under construction"}.get(tags.get("building"), "unknown")


def address(tags):
    street = tags.get("addr:street") or tags.get("addr:place")
    if street and tags.get("addr:housenumber"):
        return street + " " + tags["addr:housenumber"]


def premise(tags, url, date):
    for key in ("shop", "office", "amenity", "tourism"):
        category = tags.get(key)
        if not category or category in {"no", "vacant", "parking", "parking_space", "bench", "waste_basket",
                                        "bicycle_parking", "vending_machine", "recycling", "artwork",
                                        "drinking_water", "parking_entrance", "shelter", "post_box"}:
            continue
        if key == "tourism" and category not in {"hotel", "hostel", "guest_house", "museum", "gallery"}:
            continue
        if key == "amenity" and not tags.get("name") and category not in {
                "cafe", "restaurant", "bar", "pub", "fast_food", "pharmacy", "clinic", "school", "bank"}:
            continue
        record = dict(category=category if category != "yes" else key, source=url, evidence="Mapped")
        for field in ("name", "opening_hours", "level"):
            if tags.get(field):
                record[field] = tags[field]
        if date:
            record["date"] = date[:10]
        return record


@lru_cache(maxsize=1)
def _address_register(points_path, streets_path, addresses_path, _source_hashes):
    """Read the national address tables once for the current municipal snapshot."""
    points = json.loads(points_path.read_bytes())
    if not points["crs"]["properties"]["name"].endswith(":3346"):
        raise ValueError("Unexpected address register CRS")
    positions = []
    for feature in points["features"]:
        p = feature["properties"]
        positions.append((p["E_KOORD"], p["N_KOORD"], str(p["AOB_KODAS"]),
                          str(p["GAT_KODAS"]), p.get("formav_dat")))
    del points
    municipal_ids = {key for _, _, key, _, _ in positions}
    position_data = pickle.dumps(positions, protocol=pickle.HIGHEST_PROTOCOL)
    del positions
    with streets_path.open(encoding="utf-8-sig") as file:
        streets = {r["GAT_KODAS"]: (r["VARDAS_K"] + " " + r["TIPO_SANTRUMPA"]).strip()
                   for r in csv.DictReader(file, delimiter="|")}
    addresses = []
    with addresses_path.open(encoding="utf-8-sig") as file:
        for row in csv.DictReader(file, delimiter="|"):
            key = row["AOB_KODAS"]
            if key not in municipal_ids:
                continue
            street_key = row["GAT_KODAS"]
            street = streets.get(street_key)
            if not street or not row["NR"]:
                continue
            suffix = " K" + row["KORPUSO_NR"] if row["KORPUSO_NR"] else ""
            addresses.append((key, street_key, street + " " + row["NR"] + suffix))
    del municipal_ids, streets
    return position_data, pickle.dumps(addresses, protocol=pickle.HIGHEST_PROTOCOL)


def registry_points(context, municipality):
    keys = [f"addresses/adr_gra_{municipality}.json", "addresses/adr_gatves.csv", "addresses/adr_stat_lr.csv"]
    # Fetch for every area, including register hits, to verify its inputs and record its source receipts.
    paths = [context.fetch(key, RAW + key.removeprefix("addresses/")) for key in keys]
    source_hashes = tuple(context.records[key]["sha256"] for key in keys)
    # Keep one compact snapshot between districts instead of retaining the parsed tables.
    position_data, address_data = _address_register(*paths, source_hashes)
    west, south, east, north = context.bbox
    selected = {key: (Point(x, y), street_key, date) for x, y, key, street_key, date in pickle.loads(position_data)
                if west <= x <= east and south <= y <= north}
    for key, street_key, label in pickle.loads(address_data):
        item = selected.get(key)
        if item and item[1] == street_key:
            yield item[0], dict(label=label, source=REGISTRY, record=key, date=item[2], evidence="Derived")


PURPOSE_CATALOG = "https://data.gov.lt/datasets/1897/"
PURPOSE_API = "https://get.data.gov.lt/datasets/gov/rc/ntr/ntr_paskirtys/NtrPaskirtiesTipas/:format/json"


@lru_cache(maxsize=1)
def registered_points(path, modified_ns):
    from .buildings import TO_WGS84
    with ZipFile(path) as archive:
        member, = [name for name in archive.namelist() if name.endswith(".json")]
        with archive.open(member) as file:
            data = json.load(file)
    if not data["crs"]["properties"]["name"].endswith(":3346"):
        raise ValueError("Unexpected building register CRS")
    result = []
    for feature in data["features"]:
        props = feature["properties"]
        code = props.get("pask_tipas")
        if not isinstance(code, int) or not 100 <= code < 300:
            continue
        lon, lat = TO_WGS84(*feature["geometry"]["coordinates"][:2])
        result.append((lon, lat, code, props["unikalus_nr"], props["formavimo_data"], props.get("aukstu_skaicius")))
    return result


def attach_registered_uses(context, scene, mapping, owner, reviewed_records=()):
    from .buildings import REGISTRY_CATALOG, REGISTRY_ZIP, REGISTRY as BUILDING_REGISTER
    path = context.fetch("buildings/registru-centras-vilnius-points.zip", REGISTRY_ZIP)
    codes = context.fetch("buildings/ntr-purpose-types.json", PURPOSE_API)
    labels = {row["pask_tipas"]: row["pask_pav_i_en"] or row["pask_pav"]
              for row in json.loads(codes.read_bytes())["_data"]}
    profiles = {code: use for use, codes in mapping.items() for code in codes}
    west, south, east, north = context.bbox
    storeys = {key: [] for key in reviewed_records}
    for lon, lat, code, key, date, floors in registered_points(path, path.stat().st_mtime_ns):
        if storeys and key in storeys:
            storeys[key].append(floors)
        if not (west <= lon <= east and south <= lat <= north):
            continue
        activity = owner(Point(lon, lat), "NTR " + str(key))
        if activity is not None:
            record = dict(record=key, code=code, label=labels.get(code), date=date, source=REGISTRY_CATALOG)
            activity.setdefault("registeredPurposes", []).append(record)
    if not any(s.get("url") == REGISTRY_CATALOG for s in scene["sources"]):
        scene["sources"].append(dict(name=BUILDING_REGISTER, url=REGISTRY_CATALOG, license="CC BY 4.0", endpoint=REGISTRY_ZIP))
    scene["sources"].append(dict(name="Registrų centras · Registered purpose classifier", url=PURPOSE_CATALOG,
                                 endpoint=PURPOSE_API, license="CC BY 4.0"))
    for feature in scene["buildings"]["features"]:
        activity = feature["properties"]["activity"]
        records = activity.get("registeredPurposes")
        if not records:
            continue
        records.sort(key=lambda r: (r["code"], r["record"]))
        uses = {profiles.get(r["code"]) if r["label"] else None for r in records}
        if activity["use"] == "unknown" and len(uses) == 1 and None not in uses:
            activity.update(use=uses.pop(), useEvidence="Derived from registered purpose and unique footprint containment")
    return storeys


def apply_residential_facades(scene, reviews, storeys, ambiguous):
    """Revisit ordinary hall defaults after the register has identified the host building."""
    excluded = {item["target"] for item in scene.get("architecture", [])}
    for item in ambiguous:
        if item["record"].startswith("NTR "):
            excluded.update(item["candidates"])
    features = scene["buildings"]["features"]
    changed = False
    for feature in features:
        review = reviews.get(feature["id"])
        if not review or feature["id"] in excluded:
            continue
        props = feature["properties"]
        fabric = props.get("fabric", {})
        if (fabric.get("family") != "hall" or props.get("education")
                or props.get("finish", {}).get("wall_material")
                or (fabric.get("context"), props.get("building_type")) not in {
                    ("historic", "retail"), ("station", "yes")}):
            continue
        records = props["activity"].get("registeredPurposes", [])
        if (len(records) != 1 or records[0]["code"] != 140 or not records[0].get("label")
                or records[0]["record"] != review["record"]):
            continue
        floors = review["floors"]
        if (floors < 2 or props.get("floors") != floors or storeys.get(review["record"]) != [floors]
                or props.get("footprint_area_m2") != review["footprint_area_m2"]):
            continue
        if review["family"] not in {"brick", "plaster"} or not review.get("source") or not review.get("evidence"):
            raise ValueError(f"Invalid residential facade review for {feature['id']}")
        fabric.update(family=review["family"], residentialReview=review)
        changed = True
    if changed:
        scene["metrics"]["buildings"]["fabric_families"] = dict(
            Counter(f["properties"]["fabric"]["family"] for f in features if f["properties"].get("fabric"))
        )


def compile_activity(context, scene):
    features = scene["buildings"]["features"]
    shapes = [shape(f["geometry"]) for f in features]
    tree = STRtree(shapes)
    info = {}
    review = []
    config = {}
    facades = {}
    fabric = context.config.get("building_fabric_file")
    if fabric:
        spec = json.loads(context.reference(fabric).read_text())
        # Sign layouts already use the earlier fabric preview. Leave signed areas unchanged.
        if not context.config.get("business_signs"):
            area = spec.get("areas", {}).get(context.config.get("id"), {})
            facades = area.get("residential_facades", {})
        if spec.get("activity_file"):
            config = json.loads(context.reference(spec["activity_file"]).read_text())
    if local := context.config.get("osm_file"):
        osm = context.reference(local)
        stamp = (context.config.get("source") or {}).get("date")
        try:
            snapshot = datetime.date.fromisoformat(str(stamp)[:10]).isoformat()
        except ValueError as error:
            raise ValueError("A local osm_file requires a valid source.date (YYYY-MM-DD)") from error
    else:
        key = bbox_key(context.bbox)
        osm = context.fetch(f"osm-{key}.xml", f"{OSM_API}/map?bbox={','.join(map(str,context.bbox))}")
        snapshot = context.records[f"osm-{key}.xml"]["cached_at_utc"][:10]

    former_sites = {
        f"https://www.openstreetmap.org/{site}": record
        for site, record in context.config.get("former_education_sites", {}).items()
    }
    for f in features:
        p = f["properties"]
        tags = p.pop("_activity_tags", {})
        ref = p.get("osm_attribute_reference") or p.get("footprint_source")
        date = p.pop("_activity_date", None) or snapshot
        date = date[:10]
        raw = tags.get("building:use") or standing_building(tags) or p.get("building_type")
        use = mapped_use(raw)
        cultural_venue = use == "unknown" and raw in {None, "yes"} and tags.get("amenity") in {
            "theatre", "concert_hall", "arts_centre"
        }
        if cultural_venue:
            use = "public"
        info[f["id"]] = a = dict(use=use, condition=condition(tags), addresses=[], premises=[])
        p["activity"] = a
        if tags:
            a.update(source=ref, date=date, mappedType=standing_building(tags))
            if cultural_venue:
                a["useEvidence"] = "Derived from mapped cultural venue"
            elif use != "unknown":
                a["useEvidence"] = "Mapped building use" if tags.get("building:use") else "Derived from mapped building type"
            if a["condition"] != "unknown":
                a["conditionEvidence"] = "Mapped lifecycle tag"
            if tags.get("name"):
                a["mappedName"] = tags["name"]
        if addr := address(tags):
            a["addresses"].append(dict(label=addr, source=ref, date=date, evidence="Mapped"))
        if former := former_sites.get(ref):
            p["name"] = former["name"]
            a.update(use="unknown", useEvidence="Education services ceased. Current use unverified.",
                     formerEducation=former)
        elif unit := premise(tags, ref, date):
            a["premises"].append(unit)
        if use in {"office", "retail", "hotel", "public", "industrial"} and tags.get("opening_hours"):
            a["hours"] = tags["opening_hours"]

    def owner(point, ref):
        hits = tree.query(point, predicate="covered_by")
        if len(hits) == 1:
            return info[features[int(hits[0])]["id"]]
        if len(hits) > 1:
            review.append(dict(record=ref, candidates=sorted(features[int(i)]["id"] for i in hits)))
        return None

    for geometry, addr, unit, url, date in osm_activity_records(osm, snapshot):
        a = owner(geometry, url)
        if a is not None:
            if addr:
                a["addresses"].append(dict(label=addr, source=url, date=date, evidence="Derived"))
            if unit:
                a["premises"].append(dict(unit, membership="Derived from footprint containment"))
    if municipality := config.get("registry_municipality"):
        for point, record in registry_points(context, municipality):
            a = owner(point, record["record"])
            if a is not None:
                a["addresses"].append(record)
        scene["sources"].append(dict(name="Registrų centras · Address Register", url=REGISTRY, license="CC BY 4.0",
                                     endpoint=RAW + f"adr_gra_{municipality}.json"))
    if mapping := config.get("registered_uses"):
        storeys = attach_registered_uses(context, scene, mapping, owner, (r["record"] for r in facades.values()))
        if facades and 140 in mapping.get("residential", ()):
            apply_residential_facades(scene, facades, storeys, review)
    for spec in scene.get("architecture", []):
        target = spec["target"]
        if target not in info:
            continue
        glazing = config.get("frontage_glazing", []) if spec.get("overlay") else config.get("glazing", {}).get(target, [])
        roles = {color:"window" for color in glazing}
        facade = config.get("facades", {}).get(target, {})
        for role, colors in facade.get("surfaces", {}).items():
            roles.update({color:role for color in colors})
        for part in spec["parts"]:
            role = roles.get(part["color"].lower())
            if role == "warm aperture" and min((pt[1] for pt in part.get("vertices", [])), default=0) < 17:
                continue
            if role:
                part["illumination"] = role
    counts = Counter()
    for f in features:
        p, a = f["properties"], info[f["id"]]
        # Multiple sources may corroborate a label. Keep each underlying record for inspection.
        a["addresses"].sort(key=lambda r: (r["source"] != REGISTRY, r["label"], r.get("record", "")))
        a["premises"].sort(key=lambda r: r["source"])
        use = a["use"]
        residential = use == "residential"
        if residential and any(unit["category"] not in {"residential", "apartments"} for unit in a["premises"]):
            a["use"] = "mixed"
            a["useEvidence"] = "Derived from residential classification and mapped premises"
        profile = "residential" if residential else use
        if a["condition"] in {"abandoned", "unused", "under construction", "ruined"} or use == "service":
            profile = "dark"
        elif a.get("hours") == "24/7":
            profile = "continuous"
        elif use == "mixed":
            profile = "residential"
        light = dict(profile=profile)
        if a.get("hours") and profile != "dark":
            light["hours"] = a["hours"]
        # Apply a storefront only with explicit ground-floor evidence and an unambiguous schedule.
        hours = {u.get("opening_hours") for u in a["premises"] if u.get("level") == "0"}
        if len(hours) == 1 and None not in hours and profile != "dark":
            light["groundHours"] = hours.pop()
        if facade := config.get("facades", {}).get(f["id"]):
            a["facade"] = {k:v for k,v in facade.items() if k != "surfaces"}
            light["facade"] = facade["style"]
            if facade.get("wash"):
                light["facadeWash"] = facade["wash"]
        p.update(activity=a, buildingLight=light)
        counts[a["use"]] += 1
    scene["metrics"]["building_activity"] = dict(uses=dict(counts), total=len(features),
        addressed=sum(bool(a["addresses"]) for a in info.values()), premises=sum(len(a["premises"]) for a in info.values()),
        ambiguous=review, osm_snapshot=snapshot)
    if config.get("window_profiles"):
        scene["window_profiles"] = config["window_profiles"]
    if "clock" not in scene and config.get("clock"):
        scene["clock"] = config["clock"]
    return config.get("modern_residential_file"), config.get("modern_finishes_file")
