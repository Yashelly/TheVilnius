"""Compile municipal and mapped tree observations into reproducible game vegetation."""

from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from urllib.parse import urlencode

from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely import STRtree, transform
from shapely.geometry import Point, shape

from .geography_osm import OSM_SOURCE, bbox_key


INVENTORY_URL = ("https://gis.vplanas.lt/arcgis/rest/services/Interaktyvus_zemelapis2/"
                 "Zaliasis_Vilnius_public/MapServer/117")
SOURCE = {
    "name": "Vilnius municipal tree inventory",
    "url": INVENTORY_URL,
    "license": "© Vilnius City Municipality and ID Vilnius. Public query service. Redistribution license unspecified.",
}
PROJECT = Transformer.from_crs(4326, 3346, always_xy=True).transform
UNPROJECT = Transformer.from_crs(3346, 4326, always_xy=True).transform
FIELDS = "OBJECTID,RUSIS,AUKSTIS,DIAMETRAS,BUKLE,INV_DATA"


def _fetch_json(context, key, url):
    data = json.loads(context.fetch(key, url).read_text())
    if "error" in data:
        raise ValueError(f"Municipal tree inventory error: {data['error']}")
    return data


def inventory(context):
    """Cache dictionary, bounded object-ID list, and separately checked feature pages."""
    metadata = _fetch_json(context, "trees-vilnius/layer-117.json", INVENTORY_URL + "?f=json")
    domains = {field["name"]: {v["code"]: v["name"] for v in field["domain"]["codedValues"]}
               for field in metadata["fields"] if (field.get("domain") or {}).get("type") == "codedValue"}
    prefix = f"trees-vilnius/{bbox_key(context.bbox)}"
    url = INVENTORY_URL + "/query?"
    bounds = dict(geometry=",".join(map(str, context.bbox)), geometryType="esriGeometryEnvelope",
                  inSR=4326, spatialRel="esriSpatialRelIntersects")
    selection = urlencode(dict(**bounds, returnIdsOnly="true", f="json"))
    listing = _fetch_json(context, prefix + "-ids.json", url + selection)
    ids = sorted(listing["objectIds"] or [])
    features = []
    for start in range(0, len(ids), 2000):
        batch = ids[start:start + 2000]
        params = urlencode(dict(**bounds, outFields=FIELDS, returnGeometry="true", outSR=4326,
                                orderByFields="OBJECTID ASC", resultOffset=start, resultRecordCount=2000, f="json"))
        page = _fetch_json(context, f"{prefix}-page-{start}.json", url + params)
        found = sorted(item["attributes"]["OBJECTID"] for item in page["features"])
        if found != batch:
            raise ValueError(f"Incomplete municipal tree page {start} for {context.bbox}. Use a fresh cache.")
        features.extend(sorted(page["features"], key=lambda f: f["attributes"]["OBJECTID"]))
    return features, domains


# Reviewed tree taxa in the municipal dictionary. It also contains shrubs, vines and mixed beds.
# English common names are kept separate from genus-only records.
TAXA = {
    201: ("Tilia", {1: "Small-leaved lime", 80: "Large-leaved lime", 99: "Graceful linden",
                    114: "Silver lime", 115: "American basswood", 116: "Common lime"}),
    202: ("Betula", {2: "Silver birch", 27: "Downy birch", 106: "Paper birch"}),
    203: ("Acer", {3: "Norway maple", 4: "Box elder", 91: "Field maple", 92: "Amur maple",
                  93: "Sycamore maple", 89: "Silver maple", 90: "Tatar maple", 169: "Red maple"}),
    204: ("Aesculus", {5: "Horse chestnut", 58: "Red horse chestnut", 127: "Yellow buckeye"}),
    205: ("Quercus", {11: "Pedunculate oak", 24: "Northern red oak", 117: "Pin oak", 170: "Sessile oak"}),
    206: ("Picea", {8: "Norway spruce", 10: "Blue spruce", 118: "White spruce",
                    119: "Engelmann spruce", 120: "Serbian spruce"}),
    207: ("Pinus", {9: "Scots pine", 85: "Mountain pine", 86: "Austrian pine", 107: "Hooked pine"}),
    208: ("Populus", {13: "White poplar", 14: "Black poplar", 15: "Balsam poplar", 20: "European aspen",
                      121: "Fragrant poplar", 122: "Grey poplar", 123: "Canadian poplar", 124: "Eastern cottonwood"}),
    209: ("Salix", {12: "White willow", 125: "Weeping willow", 34: "Crack willow", 35: "Goat willow"}),
    210: ("Fraxinus", {17: "European ash", 97: "White ash", 128: "Green ash"}),
    211: ("Ulmus", {37: "Wych elm", 111: "European white elm", 129: "Field elm"}),
    212: ("Larix", {87: "European larch", 88: "Siberian larch"}),
    213: ("Robinia", {73: "Black locust", 175: "Pink Cascade locust"}),
    214: ("Sorbus", {7: "Rowan", 76: "Whitebeam", 77: "Swedish whitebeam"}),
    215: ("Juglans", {94: "English walnut"}),
    216: ("Crataegus", {39: "Midland hawthorn", 40: "Common hawthorn", 132: "Quebec hawthorn", 133: "Downy hawthorn"}),
    219: ("Abies", {55: "White fir", 56: "Korean fir"}),
    220: ("Thuja", {28: "Northern white cedar", 139: "Western red cedar"}),
    221: ("Taxus", {26: "European yew", 83: "Anglo-Japanese yew"}),
    105: ("Malus", {23: "Siberian crab apple", 41: "European crab apple"}),
    188: ("Pyrus", {42: "European wild pear", 172: "Broad-leaved pear"}),
    222: ("Prunus", {21: "Bird cherry", 22: "Black cherry", 140: "Cherry plum", 191: "Sweet cherry"}),
    68: ("Magnolia", {}), 104: ("Morus", {}), 131: ("Gleditsia", {}),
}
TAXON_BY_CODE = {}
for group, (genus_name, species_names) in TAXA.items():
    TAXON_BY_CODE[group] = genus_name, None
    TAXON_BY_CODE.update({code: (genus_name, name) for code, name in species_names.items()})
TAXON_BY_CODE.update({
    16: ("Alnus", "Black alder"), 18: ("Alnus", "Grey alder"), 32: ("Carpinus", "European hornbeam"),
    64: ("Fagus", "European beech"), 171: ("Ginkgo", "Ginkgo"), 57: ("Chamaecyparis", "Lawson cypress"),
    84: ("Pseudotsuga", "Douglas fir"), 71: ("Prunus", None), 112: ("Prunus", None), 189: ("Prunus", None),
    190: (None, None), 198: (None, None), 6: (None, None), 200: (None, None),
})
FORMS = {"tilia": "lime", "betula": "birch", "populus": "columnar", "thuja": "columnar",
         **dict.fromkeys(("pinus", "picea", "taxus", "abies", "larix", "chamaecyparis", "pseudotsuga"), "conifer")}


def _metres(value):
    """Accept bare metric OSM lengths and the explicit metre suffix; ignore unsupported units."""
    try:
        metres = float(str(value).strip().removesuffix("m").strip())
        return metres if math.isfinite(metres) and metres > 0 else None
    except (TypeError, ValueError):
        return None


def _variation(identifier):
    return int.from_bytes(sha256(identifier.encode()).digest()[:4], "big") / 2**32


def _finish(identifier, coordinates, properties, position, species, height, trunk, crown, estimated_height=None):
    form = properties["form"]
    scale = _variation(identifier)
    model_height = height or estimated_height or (6.2 + 5.2 * scale)
    if form == "stump":
        height = None
        model_height = 0.28
    spread = {"lime": 0.57, "columnar": 0.33, "conifer": 0.44, "birch": 0.46}.get(form, 0.62)
    model_trunk = trunk or max(0.055, model_height * (0.021 + 0.008 * scale))
    model_crown = crown or max(0.16, model_height * spread * (0.87 + 0.26 * scale))
    if form in {"dead", "stump"}:
        crown = None
        model_crown = model_trunk if form == "stump" else model_height * 0.35
    fallback = "Synthetic" if position == "Synthetic" else "Estimated"
    properties.update(kind="tree", height_m=round(model_height, 2), crown_diameter_m=round(model_crown, 2),
                      trunk_diameter_m=round(model_trunk, 3), evidence=dict(position=position, species=species,
                      height="Observed" if height else fallback, trunk="Observed" if trunk else fallback,
                      crown="Observed" if crown else fallback))
    return {"type": "Feature", "id": identifier, "geometry": {"type": "Point", "coordinates": coordinates},
            "properties": properties}


def _osm_observation(feature):
    p = feature["properties"]
    genus = p.get("genus") or (p.get("species") or "").split(" ")[0] or None
    form = FORMS.get((genus or "").lower(), "conifer" if p.get("leaf_type") == "needleleaved" else "broadleaf")
    circumference = _metres(p.get("circumference"))
    return dict(form=form, genus=genus, species=p.get("species"), leafType=p.get("leaf_type"),
                osmId=p["osmId"], osmTimestamp=p.get("sourceTimestamp"), sourceUrl=OSM_SOURCE["url"]), (
                    _metres(p.get("height")), circumference / math.pi if circumference else None,
                    _metres(p.get("diameter_crown")))


def _records(items, bbox, stats):
    """Prefer the most recent survey at identical coordinates, with deterministic OID ties."""
    locations = {}
    w, s, e, n = bbox
    for item in items:
        a, geometry = item["attributes"], item.get("geometry") or {}
        x, y = geometry.get("x"), geometry.get("y")
        if x is None or y is None or not (w <= x <= e and s <= y <= n):
            stats["outsideOrMissingLocation"] += 1
            continue
        coords = x, y
        previous = locations.get(coords)
        if previous:
            stats["coLocatedRecords"] += 1
        if not previous or (a["INV_DATA"] or 0, -a["OBJECTID"]) > (previous["INV_DATA"] or 0, -previous["OBJECTID"]):
            locations[coords] = a
    trees = []
    for coords, a in sorted(locations.items(), key=lambda entry: entry[1]["OBJECTID"]):
        unidentified_trunk = a["RUSIS"] in {0, None} and _metres(a["DIAMETRAS"])
        if a["RUSIS"] in TAXON_BY_CODE or unidentified_trunk or (a["RUSIS"] in {None, 0} and a["BUKLE"] == 5):
            trees.append((coords, a))
        else:
            stats["nonTreeOrUnclassified"] += 1
    return trees


def _matches(mapped, municipal):
    """Accept reciprocal nearest points within four metres with at least one metre of clearance."""
    if not mapped or not municipal:
        return {}, {}
    osm_xy = [PROJECT(*f["geometry"]["coordinates"]) for f in mapped]
    inventory_xy = [PROJECT(*coords) for coords, _ in municipal]
    osm_tree = cKDTree(osm_xy)
    tree = cKDTree(inventory_xy)
    municipal_dist, municipal_indices = tree.query(osm_xy, k=2)
    osm_dist, osm_indices = osm_tree.query(inventory_xy, k=2)
    matches, unresolved = {}, {}
    for i, (dist, nearest) in enumerate(zip(municipal_dist, municipal_indices)):
        j = int(nearest[0])
        if dist[0] > 4:
            continue
        if i == osm_indices[j][0] and dist[1] - dist[0] >= 1 and osm_dist[j][1] - osm_dist[j][0] >= 1:
            matches[j] = i
        else:
            candidates = tree.query_ball_point(osm_xy[i], 4)
            unresolved[i] = sorted(municipal[k][1]["OBJECTID"] for k in candidates)
    return matches, unresolved


def _municipal_tree(record, osm, domains):
    coords, a = record
    code = a["RUSIS"]
    genus, species = TAXON_BY_CODE.get(code, (None, None))
    properties, osm_sizes = _osm_observation(osm) if osm else ({}, (None, None, None))
    if not genus and properties.get("genus"):
        genus = properties["genus"]
    if not species and osm and properties.get("genus") == genus:
        species = properties.get("species")
    form = FORMS.get(genus.lower(), "broadleaf") if genus else properties.get("form", "broadleaf")
    condition = a["BUKLE"]
    if condition == 5 or code == 6:
        form = "stump"
    elif condition == 4:
        form = "dead"
    date = datetime.fromtimestamp(a["INV_DATA"]/1000, tz=timezone.utc).date().isoformat() if a["INV_DATA"] else None
    properties.update(genus=genus, species=species, speciesLabel=domains["RUSIS"].get(code),
                      inventoryId=a["OBJECTID"], inventorySpeciesCode=code, conditionCode=condition,
                      surveyDate=date, form=form, sourceUrl=INVENTORY_URL)
    height = _metres(a["AUKSTIS"])
    diameter = _metres(a["DIAMETRAS"])
    estimated_height = None
    # Some survey batches repeat 40–175 m for 2–10 cm nursery stems. Keep the
    # value for review; the service does not document a unit correction.
    if height and (height > 75 or (diameter and height >= 35 and height > 3 * diameter)):
        properties["flaggedInventoryHeightM"] = height
        height = None
        if diameter:
            estimated_height = min(12, max(0.5, 0.55 * diameter))
    # Do not let an unverified legacy crown measurement replace the current stump or dry tree.
    feature = _finish(osm["id"] if osm else f"vilnius-tree-{a['OBJECTID']}", coords, properties,
                      "Observed", "Observed" if species else "Unknown", height or osm_sizes[0],
                      diameter/100 if diameter else osm_sizes[1], osm_sizes[2], estimated_height)
    if not diameter and osm_sizes[1]:
        feature["properties"]["evidence"]["trunk"] = "Derived"
    if osm:
        properties["speciesSource"] = "municipal" if TAXON_BY_CODE.get(code, (None, None))[1] else "osm" if species else None
        properties["dimensionSources"] = {
            "height": "municipal" if height and form != "stump" else "osm" if osm_sizes[0] and form != "stump" else "model",
            "trunk": "municipal" if diameter else "osm" if osm_sizes[1] else "model",
            "crown": "osm" if osm_sizes[2] and form not in {"dead", "stump"} else "model",
        }
    return feature


def _woodland_fill(land_cover, trees, sparse_woodlands=(), stride=1):
    """Fill unrecorded components and surveyed gaps in explicitly reviewed woods."""

    index = STRtree([Point(f["geometry"]["coordinates"]) for f in trees])
    if sparse_woodlands:
        metric_index = STRtree([Point(PROJECT(*f["geometry"]["coordinates"])) for f in trees])
    for cover in land_cover["features"]:
        if cover["properties"]["cover"] != "woodland":
            continue
        geometry = shape(cover["geometry"])
        parts = geometry.geoms if geometry.geom_type == "MultiPolygon" else [geometry]
        sparse = cover["id"] in sparse_woodlands
        for part in parts:
            if not sparse and len(index.query(part, predicate="intersects")):
                continue
            polygon = transform(part, PROJECT, interleaved=False)
            if sparse:
                # The resolved cover has already removed roads, paths, buildings,
                # water and other mapped surfaces. Keep trunks back from their edges.
                polygon = polygon.buffer(-2.5)
            if polygon.is_empty:
                continue
            left, bottom, right, top = polygon.bounds
            # Keep a subset of the original 9 m grid. A shared trunk keeps its
            # identity, coordinates and crown even across a change of density.
            step = 9
            def cells(low, high):
                return range(math.floor(low / (step * stride)) * stride, math.ceil(high / step), stride)

            for i in cells(left, right):
                for j in cells(bottom, top):
                    identifier = f"wood-tree-{i}-{j}"
                    x = (i + 0.18 + 0.64 * _variation(identifier + "x")) * step
                    y = (j + 0.18 + 0.64 * _variation(identifier + "y")) * step
                    point = Point(x, y)
                    if not polygon.contains(point):
                        continue
                    if sparse and len(metric_index.query(point, predicate="dwithin", distance=9)):
                        continue
                    leaf_type = cover["properties"].get("leafType")
                    needle = leaf_type == "needleleaved" or (
                        leaf_type not in {"broadleaved", "needleleaved"} and _variation(identifier + "f") < 0.28)
                    props = dict(form="conifer" if needle else "broadleaf", leafType=leaf_type,
                                 species=None, genus=None, coverId=cover["id"], sourceUrl=OSM_SOURCE["url"])
                    yield _finish(identifier, list(UNPROJECT(x, y)), props, "Synthetic", "Unknown", None, None, None)


def _street_clearance(trees, geography, review):
    """Withhold only reviewed trunks still intersecting a surface at ground level."""
    streets = {f["id"]: f for f in geography["features"] if f["id"] in review}
    by_id = {f["id"]: f for f in trees}
    conflicts = {}
    for street_id, tree_ids in review.items():
        feature = streets.get(street_id)
        if not feature:
            raise ValueError(f"Unknown tree clearance street: {street_id}")
        props = feature["properties"]
        width = props.get("width")
        if (props.get("kind") not in {"road", "path"} or feature["geometry"]["type"] != "LineString"
                or props.get("bridge") or props.get("tunnel") or props.get("deck_outline_id")
                or not isinstance(width, (int, float)) or not math.isfinite(width) or width <= 0):
            raise ValueError(f"Expected a ground street with a width: {street_id}")
        line = transform(shape(feature["geometry"]), PROJECT, interleaved=False)
        surface = line.buffer(width / 2, cap_style="flat")
        for tree_id in tree_ids:
            tree = by_id.get(tree_id)
            if tree is None:
                continue  # The inventory may have changed since review.
            coords = tree["geometry"]["coordinates"]
            radius = tree["properties"]["trunk_diameter_m"] / 2
            if surface.distance(Point(PROJECT(*coords))) < radius:
                conflict = conflicts.setdefault(tree_id, dict(id=tree_id, coordinates=coords, streets=[]))
                conflict["streets"].append(street_id)
    return [tree for tree in trees if tree["id"] not in conflicts], list(conflicts.values())


def build_vegetation(context, geography, buildings, land_cover):
    """Return canonical trees, coverage and source credits for a bounded detail scene."""
    mapped = sorted((f for f in geography["features"] if f["properties"]["kind"] == "tree"), key=lambda f: f["id"])
    adapter = context.config.get("vegetation_source")
    if adapter not in {None, "vilnius"}:
        raise ValueError(f"Unknown vegetation source adapter: {adapter}")
    records, domains = inventory(context) if adapter else ([], {})
    counters = Counter()
    municipal = _records(records, context.bbox, counters)
    matches, unresolved = _matches(mapped, municipal)
    occupied_osm = set(matches.values()) | set(unresolved)
    trees = []
    for j, record in enumerate(municipal):
        if record[1]["RUSIS"] == 200:
            counters["removedTrees"] += 1
            continue
        osm = mapped[matches[j]] if j in matches else None
        trees.append(_municipal_tree(record, osm, domains))
    for i, feature in enumerate(mapped):
        if i not in occupied_osm:
            props, sizes = _osm_observation(feature)
            tree = _finish(feature["id"], feature["geometry"]["coordinates"], props, "Observed",
                           "Observed" if props["species"] else "Unknown", *sizes)
            if sizes[1]:
                props["evidence"]["trunk"] = "Derived"
            trees.append(tree)
    # Document discrepancies instead of moving a surveyed trunk out of a roof or river.
    forbidden = [shape(f["geometry"]) for f in buildings["features"]]
    forbidden += [shape(f["geometry"]) for f in geography["features"] if f["properties"]["kind"] == "water"
                  and f["geometry"]["type"] in {"Polygon", "MultiPolygon"}]
    obstacles = STRtree(forbidden)
    clear = [tree for tree in trees if not len(obstacles.query(Point(tree["geometry"]["coordinates"]),
                                                              predicate="within"))]
    sparse_woodlands = context.config.get("sparse_woodlands", ())
    available_woodlands = {f["id"] for f in land_cover["features"] if f["properties"]["cover"] == "woodland"}
    if set(sparse_woodlands) - available_woodlands:
        raise ValueError(f"Unknown sparse woodland in {context.config['id']}")
    stride = context.config.get("woodland_stride", 1)
    if type(stride) is not int or not 1 <= stride <= 3:
        raise ValueError("Woodland stride must be 1, 2 or 3.")
    synthetic = list(_woodland_fill(land_cover, trees, sparse_woodlands, stride))
    rendered = sorted(clear + synthetic, key=lambda f: f["id"])
    review = context.config.get("tree_clearance")
    if review:
        rendered, street_conflicts = _street_clearance(rendered, geography, review)
    for tree in rendered:
        if "flaggedInventoryHeightM" in tree["properties"]:
            counters["flaggedInventoryHeights"] += 1
    stats = {
        **counters, "inventoryRows": len(records), "mappedTrees": len(mapped), "matched": len(matches),
        "ambiguous": len(unresolved),
        "ambiguousCandidates": [{"osmId": mapped[i]["properties"]["osmId"], "inventoryIds": ids}
                                for i, ids in sorted(unresolved.items())],
        "footprintOrWaterConflicts": len(trees) - len(clear), "synthetic": len(synthetic), "total": len(rendered),
        "knownSpecies": sum(bool(f["properties"]["species"]) for f in rendered),
        "observedHeight": sum(f["properties"]["evidence"]["height"] == "Observed" for f in rendered),
        "forms": dict(Counter(f["properties"]["form"] for f in rendered)),
        "method": "EPSG:3346 reciprocal nearest neighbours within 4 m with a 1 m margin. "
                  "Ambiguous OSM points yield to inventory positions. "
                  "Woodland components without observations use a deterministic 9 m grid. "
                  "Unmeasured dimensions and crown silhouettes are illustrative.",
    }
    if stride > 1:
        stats["woodlandStride"] = stride
        stats["method"] += f" Synthetic woodland samples retain every {stride} cells on each axis."
    if sparse_woodlands:
        stats["sparseWoodlandFill"] = dict(coverIds=sparse_woodlands, observationClearanceM=9,
                                            boundaryClearanceM=2.5)
    if review:
        stats["streetConflicts"] = street_conflicts
    sources = [SOURCE] if adapter else []
    return {"type": "FeatureCollection", "features": rendered}, stats, sources
