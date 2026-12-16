"""Derive lawn and meadow polygons from the Vilnius mowing inventory legend."""

import json
from urllib.parse import urlencode

from .geography_osm import bbox_key

LAYER = ("https://gis.vplanas.lt/arcgis/rest/services/Interaktyvus_zemelapis2/"
         "Miesto_tvarkymas_VMSA/MapServer/37")
MOWING_SOURCE = {
    "name": "Vilnius municipal GIS · mowing areas",
    "url": LAYER,
    "license": "Public municipal GIS service. Redistribution terms unverified.",
}


def municipal_lawns(context):
    """Fetch complete bounded geometry and decode the paired municipal category fields."""
    def read(key, url):
        data = json.loads(context.fetch(key, url).read_text())
        if "error" in data:
            raise ValueError(f"Municipal mowing inventory: {data['error']}")
        return data

    layer = read("vilnius-mowing-legend.json", LAYER + "?f=json")
    renderer = layer["drawingInfo"]["renderer"]
    if (renderer["field1"], renderer["field2"]) != ("TIPAS", "ZONA"):
        raise ValueError("Unexpected municipal mowing classification fields.")
    classes = {}
    for item in renderer["uniqueValueInfos"]:
        label = item["label"].lower()
        if label == "veja":
            classes[item["value"]] = "lawn"
        elif "pieva" in label:
            classes[item["value"]] = "meadow"

    prefix = "vilnius-mowing-" + bbox_key(context.bbox)
    request = urlencode(dict(geometry=",".join(map(str, context.bbox)), inSR=4326,
                             geometryType="esriGeometryEnvelope", spatialRel="esriSpatialRelIntersects",
                             returnIdsOnly="true", f="json"))
    ids = sorted(set(read(prefix + "-ids.json", LAYER + "/query?" + request)["objectIds"] or []))
    features = []
    for start in range(0, len(ids), 128):
        batch = ids[start:start + 128]
        query = urlencode(dict(objectIds=",".join(map(str, batch)), outFields="OBJECTID,TIPAS,ZONA",
                               returnGeometry="true", outSR=4326, geometryPrecision=7, f="geojson"))
        page = read(f"{prefix}-{start}.geojson", LAYER + "/query?" + query)
        rows = sorted(page["features"], key=lambda f: f["properties"]["OBJECTID"])
        if [f["properties"]["OBJECTID"] for f in rows] != batch:
            raise ValueError("Incomplete municipal mowing geometry page.")
        for row in rows:
            p = row["properties"]
            cover = classes.get(f"{p['TIPAS']},{p['ZONA']}")
            if not cover or not row.get("geometry"):
                continue
            features.append({
                "type": "Feature", "id": f"vilnius-mowing-{p['OBJECTID']}",
                "geometry": row["geometry"],
                "properties": {"cover": cover, "status": "Derived", "sourceUrl": LAYER,
                               "inventoryId": p["OBJECTID"], "mowingType": p["TIPAS"], "zone": p["ZONA"]},
            })
    return features
