import csv
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from shapely.geometry import Polygon, box, mapping
from harness.building_activity import attach_registered_uses, compile_activity, registry_points, standing_building
from harness.context import digest


class BuildingActivityTest(unittest.TestCase):
    def test_local_extract_uses_the_snapshot_date_and_requires_no_request(self):
        building = dict(id="home", geometry=mapping(box(0, 0, 2, 2)),
                        properties=dict(_activity_tags={"building": "apartments"}, footprint_source="fixture"))
        scene = dict(sources=[], metrics={}, buildings=dict(features=[building]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "area.osm"
            path.write_text('<osm><node id="1" lon="1" lat="1"><tag k="shop" v="bakery"/></node></osm>')
            config = dict(osm_file=path.name, source={"date": "2026-12-20"})
            ctx = SimpleNamespace(config=config, reference=lambda name: Path(tmp) / name)
            compile_activity(ctx, scene)
            self.assertEqual(scene["metrics"]["building_activity"]["osm_snapshot"], "2026-12-20")
            self.assertEqual(building["properties"]["activity"]["date"], "2026-12-20")
            self.assertEqual(len(building["properties"]["activity"]["premises"]), 1)
            del config["source"]
            with self.assertRaisesRegex(ValueError, "source.date"):
                compile_activity(ctx, scene)

    def test_explicit_lifecycle_geometry(self):
        self.assertEqual(standing_building({"disused:building": "office"}), "office")
        self.assertIsNone(standing_building({"demolished:building": "retail"}))
        self.assertIsNone(standing_building({"building": "no", "abandoned:building": "office"}))

    def test_unique_containment_hours_courtyards_and_shared_boundaries(self):
        outline = Polygon([(0,0),(7,0),(7,7),(0,7)], [[(3,3),(4,3),(4,4),(3,4)]])
        def building(key, geometry, tags):
            return dict(id=key, geometry=mapping(geometry), properties=dict(_activity_tags=tags, footprint_source='fixture'))
        scene = dict(sources=[], metrics={}, buildings=dict(features=[
            building('a', outline, {'building':'apartments'}),
            building('b', box(7,0,9,7), {'abandoned:building':'office'})]))
        content = """<osm>
        <node id="1" lon="1" lat="1"><tag k="shop" v="bakery"/><tag k="level" v="0"/><tag k="opening_hours" v="24/7"/></node>
        <node id="2" lon="7" lat="1"><tag k="shop" v="clothes"/></node>
        <node id="3" lon="3.5" lat="3.5"><tag k="shop" v="florist"/></node>
        <node id="4" lon="2" lat="1"/><node id="5" lon="2" lat="2"/>
        <way id="6"><nd ref="1"/><nd ref="4"/><nd ref="5"/><nd ref="1"/><tag k="office" v="lawyer"/></way>
        </osm>"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'osm.xml'
            path.write_text(content)
            ctx = SimpleNamespace(config={}, bbox=(0,0,9,7), fetch=lambda *args: path,
                                  records={'osm-unit.xml':{'cached_at_utc':'2026-12-01'}})
            with patch('harness.building_activity.bbox_key', return_value='unit'):
                compile_activity(ctx,scene)
        first, second = [f['properties'] for f in scene['buildings']['features']]
        self.assertEqual(first['activity']['use'],'mixed')
        self.assertEqual(first['buildingLight'],{'profile':'residential','groundHours':'24/7'})
        self.assertEqual({p['category'] for p in first['activity']['premises']},{'bakery','lawyer'})
        self.assertEqual(second['buildingLight']['profile'],'dark')
        self.assertEqual(second['activity']['use'],'office')
        self.assertEqual(scene['metrics']['building_activity']['ambiguous'][0]['candidates'], ['a','b'])

    def test_mapped_theatre_identifies_generic_building_use(self):
        def feature(key, footprint, tags):
            return dict(id=key, geometry=mapping(footprint), properties={
                "_activity_tags": tags,
                "footprint_source": "fixture",
            })

        scene = dict(sources=[], metrics={}, buildings=dict(features=[
            feature("theatre", box(0, 0, 1, 1), {"building": "yes", "amenity": "theatre"}),
            feature("apartments", box(1, 0, 2, 1), {"building": "apartments", "amenity": "theatre"}),
        ]))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "osm.xml"
            path.write_text("<osm/>")
            ctx = SimpleNamespace(config={}, bbox=(0, 0, 2, 1), fetch=lambda *args: path,
                                  records={"osm-unit.xml": {"cached_at_utc": "2026-12-01"}})
            with patch("harness.building_activity.bbox_key", return_value="unit"):
                compile_activity(ctx, scene)

        theatre, apartments = [item["properties"]["activity"] for item in scene["buildings"]["features"]]
        self.assertEqual(theatre["use"], "public")
        self.assertEqual(theatre["useEvidence"], "Derived from mapped cultural venue")
        self.assertEqual(apartments["use"], "residential")

    def test_address_register_reuses_snapshot_across_districts_and_reloads_when_a_receipt_changes(self):
        def point(x, key, street, date=None):
            return {"properties": {"E_KOORD": x, "N_KOORD": 1, "AOB_KODAS": key, "GAT_KODAS": street,
                                   "formav_dat": date}}

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "adr_gra_13.json").write_text(json.dumps({
                "crs": {"properties": {"name": "EPSG:3346"}},
                "features": [point(1, 21, 3, "2026-01-01"), point(3, 21, 4), point(2, 22, 3)],
            }))
            streets = root / "adr_gatves.csv"
            street_rows = "GAT_KODAS|VARDAS_K|TIPO_SANTRUMPA\n3|Vokiečių|g.\n4|Vilniaus|g.\n"
            streets.write_text(street_rows, encoding="utf-8-sig")
            (root / "adr_stat_lr.csv").write_text(
                "AOB_KODAS|GAT_KODAS|NR|KORPUSO_NR\n22|3|5|A\n21|4|9|\n21|3|7|\n"
            )

            def get_points(bounds):
                records = {}

                def fetch(key, _):
                    path = root / Path(key).name
                    records[key] = {"sha256": digest(path)}
                    return path

                context = SimpleNamespace(bbox=bounds, fetch=fetch, records=records)
                points = [(p.x, r["label"], r["date"]) for p, r in registry_points(context, 13)]
                self.assertEqual(len(records), 3)
                return points

            with patch("harness.building_activity.csv.DictReader", wraps=csv.DictReader) as reader:
                self.assertEqual(get_points((0, 0, 2, 2)),
                                 [(2, "Vokiečių g. 5 KA", None), (1, "Vokiečių g. 7", "2026-01-01")])
                self.assertEqual(get_points((3, 0, 4, 2)), [(3, "Vilniaus g. 9", None)])
                self.assertEqual(reader.call_count, 2)
                streets.write_text(street_rows.replace("Vilniaus", "Gedimino"), encoding="utf-8-sig")
                self.assertEqual(get_points((3, 0, 4, 2)), [(3, "Gedimino g. 9", None)])
                self.assertEqual(reader.call_count, 4)

    def test_registered_use_requires_agreement_and_preserves_mapped_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"source.json"
            path.write_text(json.dumps({"_data": [
                {"pask_tipas":110,"pask_pav_i_en":"Single-family","pask_pav":"Vienbučių"},
                {"pask_tipas":210,"pask_pav_i_en":"Administrative","pask_pav":"Administracinių"}]}))
            inputs = [(1,1,110,"unique","2026-12-01",2),(2,1,110,"house","2026-12-01",1),
                      (2,1,210,"office","2026-12-01",1),(3,1,210,"different","2026-12-01",None)]
            activities = [{"use":"unknown"},{"use":"unknown"},{"use":"retail"}]
            ctx = SimpleNamespace(bbox=(0,0,4,4),fetch=lambda *args: path)
            scene = {"sources":[],"buildings":{"features":[{"properties":{"activity":a}} for a in activities]}}
            with patch("harness.building_activity.registered_points",return_value=inputs):
                attach_registered_uses(ctx,scene,{"residential":[110],"office":[210]},lambda p,_: activities[int(p.x)-1])
            self.assertEqual([a["use"] for a in activities], ["residential","unknown","retail"])
            self.assertEqual(len(activities[1]["registeredPurposes"]),2)
