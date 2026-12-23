"""Use dated apartment records to refine ordinary Vilnius panel defaults at build time."""

from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from zipfile import ZipFile

from pyproj import Transformer
from shapely import STRtree, points, transform
from shapely.geometry import Point, shape


TO_METRIC = Transformer.from_crs(4326, 3346, always_xy=True).transform
FAMILY = "contemporary"
REGISTER_KEY = "buildings/registru-centras-vilnius-points.zip"


@lru_cache(maxsize=1)
def registry_index(path, checksum):
    """Include every point, even utility structures omitted from registered building uses."""
    with ZipFile(path) as archive:
        member, = [name for name in archive.namelist() if name.endswith(".json")]
        with archive.open(member) as stream:
            geo = json.load(stream)
    if not geo["crs"]["properties"]["name"].endswith(":3346"):
        raise ValueError("Unexpected building register CRS")
    seen, apartments, coordinates = set(), {}, []
    for feature in geo["features"]:
        props = feature["properties"]
        key = props["unikalus_nr"]
        x, y = feature["geometry"]["coordinates"][:2]
        coordinates.append((x, y))
        if key in seen:
            apartments.pop(key, None)
            continue
        seen.add(key)
        if props.get("pask_tipas") == 140 and props.get("sav_kodas") == 13:
            apartments[key] = [props.get("aukstu_skaicius"), round(x, 3), round(y, 3)]
    return STRtree(points(coordinates)), apartments


def with_registry(profile, path, checksum=None):
    """Keep only links that still agree with the actual building register in the source cache."""
    tree, apartments = registry_index(path, checksum or sha256(path.read_bytes()).hexdigest())
    keep = {key: entry for key, entry in profile["records"].items() if entry[1:] == apartments.get(key)}
    return dict(profile, records=keep, point_tree=tree)


def load_profile(context, filename, finishes=None):
    """The released engine pin must continue to produce scenes its viewer can read."""
    if not filename:
        return None
    from .city_classify import WALL_PALETTES
    if FAMILY not in WALL_PALETTES:
        return None
    from .buildings import REGISTRY_ZIP
    profile = json.loads(context.reference(filename).read_bytes())
    if not profile["records"] or profile["registry"]["endpoint"] != REGISTRY_ZIP:
        raise ValueError("Invalid Vilnius apartment age index")
    if finishes:
        profile["finishes"] = json.loads(context.reference(finishes).read_bytes())
    path = context.fetch(REGISTER_KEY, REGISTRY_ZIP)
    return with_registry(profile, path, context.records[REGISTER_KEY]["sha256"])


def unique_records(profile, properties):
    owners = Counter(record["record"] for props in properties
                     for record in props.get("activity", {}).get("registeredPurposes", []))
    return {key: entry for key, entry in profile["records"].items() if owners[key] == 1}


def atlas_profile(profile, summaries, removed, restored):
    """Count surviving owners across districts, including any restored portions of removed shells."""
    if not profile:
        return None
    # Merging an outline or a facade never replaces the owner's registered purposes.
    properties = (props for scene in summaries for fid, props in scene["properties"].items()
                  if fid not in removed.get(scene["id"], {}) or fid in restored.get(scene["id"], {}))
    return dict(profile, records=unique_records(profile, properties))


def ordinary(fabric, props, year, floors):
    """Keep authored designs, renovations and stronger or contradictory records intact."""
    recent = (fabric["family"] == "rendered" and fabric.get("rule") in
              {"recent-apartments", "recent-apartments-finish"} and fabric.get("variant") == "recent-apartment-building")
    if not recent and (fabric["family"] != "panel" or fabric.get("variant") or fabric.get("wall_color")):
        return False
    facts = fabric.get("facts") or {}
    if (props.get("year_built") not in (None, year) or props.get("renovated_year") or props.get("renovated")
            or facts.get("renovated_year") or (facts.get("renovated") or {}).get("value")
            or any(key in facts for key in ("wall_color", "wall_colour", "color", "colour"))
            or any(fact.get("conflict") for fact in facts.values() if isinstance(fact, dict))
            or (facts.get("finish") or {}).get("value") not in (None, "plaster")
            or (fabric.get("use") or {}).get("value") not in (None, "residential", "mixed")):
        return False
    return all((facts.get(name) or {}).get("value") in (None, expected)
               for name, expected in (("year_built", year), ("floors", floors)))


def apply_finish(feature, finishes, record):
    """Only paint an individual scheme when the footprint, building number and address agree."""
    props = feature["properties"]
    review = finishes.get("buildings", {}).get(feature["id"])
    if not review or review["record"] != record:
        return
    addresses = {address.get("label") for address in props["activity"].get("addresses", [])}
    if addresses != {review["address"]}:
        return
    variant = review["project"]
    project = finishes["projects"][variant]
    fabric = props["fabric"]
    fabric.update(wall_color=project["colour"], label=project["label"], variant=variant)
    if project.get("reference"):
        fabric["modernReview"]["reference"] = project["reference"]


def apply_modern_residential(scene, profile, ambiguous=()):
    """Refine the envelope only. Registry ownership is established by the activity stage."""
    features = scene["buildings"]["features"]
    excluded = {item["target"] for item in scene.get("architecture", [])}
    # Sign models were fitted to the earlier family and must stay aligned with its windows.
    excluded.update(item["properties"]["host"] for item in scene.get("business_signs", {}).get("features", []))
    for item in ambiguous:
        if item["record"].startswith("NTR "):
            excluded.update(item["candidates"])
    eligible = unique_records(profile, (feature["properties"] for feature in features))
    changed = 0
    for feature in features:
        props = feature["properties"]
        fabric = props.get("fabric", {})
        activity = props.get("activity", {})
        records = activity.get("registeredPurposes", [])
        if (fabric.get("family") not in ("panel", "rendered") or fabric.get("roof") != "flat"
                or feature["id"] in excluded or props.get("education") or props.get("roof_plan")
                or props.get("finish") or activity.get("facade") or fabric.get("panel_entrances")
                or props.get("building_type") not in {None, "apartments", "residential", "yes"}
                or activity.get("use") not in {None, "residential", "mixed", "unknown"}
                or activity.get("condition") not in {None, "unknown", "active"}
                or len(records) != 1 or records[0]["code"] != 140):
            continue
        key = records[0]["record"]
        entry = eligible.get(key)
        if not entry:
            continue
        year, floors, x, y = entry
        if (not 2010 <= year <= int(profile["source"]["date"][:4]) or not 4 <= floors <= 100
                or props.get("floors") != floors or not 2.4 * floors <= props["height_m"] <= 4.5 * floors
                or not ordinary(fabric, props, year, floors)):
            continue
        if not feature.get("geometry"):
            continue
        polygon = transform(shape(feature["geometry"]), TO_METRIC, interleaved=False)
        point = Point(x, y)
        if (not polygon.is_valid or polygon.area < 80 or not polygon.contains(point)
                or polygon.boundary.distance(point) < 2
                or len(profile["point_tree"].query(polygon, predicate="covers")) != 1):
            continue
        # Keep the existing facts and any mapped apartment entrances, even when the old
        # family used a generic paint preset. Record the new decision separately.
        for field in ("basis", "label", "variant"):
            fabric.pop(field, None)
        fabric.update(family=FAMILY, rule="registered-recent-apartments", evidence="Synthetic",
                      modernReview=dict(record=key, completion=year, storeys=floors,
                                        source=profile["source"]["url"], date=profile["source"]["date"],
                                        status="Synthetic"))
        apply_finish(feature, profile.get("finishes", {}), key)
        changed += 1
    if changed:
        if "metrics" not in scene:
            scene["metrics"] = {}
        metrics = scene["metrics"].setdefault("buildings", {})
        fabrics = [f["properties"]["fabric"] for f in features if f["properties"].get("fabric")]
        for suffix, field in (("families", "family"), ("rules", "rule"), ("basis", "basis"), ("evidence", "evidence")):
            key = "fabric_" + suffix
            if field == "family" or key in metrics:
                counts = Counter(f[field] for f in fabrics if f.get(field))
                metrics[key] = dict(sorted(counts.items()))
        if "sources" not in scene:
            scene["sources"] = []
        sources = scene["sources"]
        if not any(item.get("url") == profile["source"]["url"] for item in sources):
            sources.append(profile["source"])
    return changed


def refine_apartments(scene, profile, config):
    # Older sample sign models do not have a dedicated host layer.
    if not profile or (config.get("business_signs") and "business_signs" not in scene):
        return 0
    ambiguous = scene["metrics"].get("building_activity", {}).get("ambiguous", ())
    return apply_modern_residential(scene, profile, ambiguous)
