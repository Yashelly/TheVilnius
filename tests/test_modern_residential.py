import csv
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pyproj import Transformer
from shapely import STRtree, transform
from shapely.geometry import Point, box, mapping

from harness.modern_residential import (
    FAMILY, REGISTER_KEY, apply_modern_residential, atlas_profile, load_profile, refine_apartments, with_registry,
)
from scripts.modern_residential import POINTS, derive


TO_WGS84 = Transformer.from_crs(3346, 4326, always_xy=True).transform
X, Y = 582000, 6063500


def apartment(key="building"):
    geometry = transform(box(X - 10, Y - 6, X + 10, Y + 6), TO_WGS84, interleaved=False)
    return dict(id=key, geometry=mapping(geometry), properties=dict(
        building_type="apartments", height_m=19.2, floors=6,
        fabric=dict(context="timber", family="panel", roof="flat"),
        activity=dict(use="mixed", registeredPurposes=[dict(code=140, record="home")],
                      premises=[dict(category="shop")]),
        buildingLight=dict(profile="residential", groundHours="10:00-17:00")))


def profile():
    return dict(records={"home": [2022, 6, X, Y]}, point_tree=STRtree([Point(X, Y)]),
                source=dict(url="https://example.org/homes", date="2025-09-12"))


class ModernResidentialTests(unittest.TestCase):
    def setUp(self):
        self.scene = dict(buildings=dict(features=[apartment()]), sources=[], metrics={})

    def test_owner_can_supply_the_register_after_another_copy_supplies_the_panel(self):
        feature = self.scene["buildings"]["features"][0]
        props = feature["properties"]
        former = deepcopy(props)
        props["fabric"].update(context="office", family="plaster")
        self.assertEqual(refine_apartments(self.scene, profile(), {}), 0)
        props["fabric"] = former["fabric"].copy()
        self.assertEqual(refine_apartments(self.scene, profile(), {}), 1)
        self.assertEqual(props["fabric"]["family"], FAMILY)
        self.assertEqual(props["fabric"]["modernReview"]["completion"], 2022)
        self.assertEqual(props["fabric"]["context"], "timber")
        self.assertEqual(props["fabric"]["roof"], "flat")
        self.assertEqual(dict(props, fabric=former["fabric"]), former)
        self.assertEqual(self.scene["metrics"]["buildings"]["fabric_families"], {FAMILY: 1})
        self.assertEqual(self.scene["sources"], [profile()["source"]])
        self.assertEqual(refine_apartments(self.scene, profile(), {}), 0)

    def test_insufficient_evidence_keeps_the_panel(self):
        registered = dict(record="home", code=140)
        for changes in (dict(floors=5), dict(floors=None), dict(height_m=8), dict(height_m=75),
                        dict(finish={"wall_material": "wood"}), dict(finish={"wall_color": "#444444"}),
                        dict(roof_plan={"runs": [{}]}),
                        dict(activity={"registeredPurposes": [registered], "facade": {"style": "reviewed"}}),
                        dict(building_type="industrial"), dict(education={"kind": "school"}),
                        dict(fabric=dict(family="panel", roof="hipped")),
                        dict(fabric=dict(family="brick", roof="flat")), dict(activity={}),
                        dict(activity={"registeredPurposes": [registered, registered]}),
                        dict(activity={"registeredPurposes": [dict(registered, code=210)]}),
                        dict(activity={"registeredPurposes": [dict(registered, record="other")]}),
                        dict(activity={"registeredPurposes": [registered], "condition": "ruined"}),
                        dict(activity={"registeredPurposes": [registered], "use": "office"})):
            with self.subTest(changes=changes):
                scene = deepcopy(self.scene)
                scene["buildings"]["features"][0]["properties"].update(changes)
                original = deepcopy(scene)
                self.assertEqual(apply_modern_residential(scene, profile()), 0)
                self.assertEqual(scene, original)
        for row in ([1990, 6, X, Y], [2030, 6, X, Y], [2022, 6, X + 9, Y], [2022, 6, X + 25, Y]):
            self.assertEqual(apply_modern_residential(self.scene, dict(profile(), records={"home": row})), 0)

    def test_ambiguous_and_authored_hosts_remain_unchanged(self):
        self.assertEqual(refine_apartments(self.scene, profile(), {"business_signs": {"names": True}}), 0)
        self.assertEqual(apply_modern_residential(self.scene, profile(),
                         [dict(record="NTR related", candidates=["building", "other"])]), 0)
        self.assertEqual(apply_modern_residential(dict(self.scene, architecture=[dict(target="building")]), profile()), 0)
        self.scene["buildings"]["features"].append(apartment("other"))
        self.assertEqual(apply_modern_residential(self.scene, profile()), 0)

    def test_finish_requires_the_exact_record_address_and_footprint_and_preserves_known_facts(self):
        finish = dict(buildings={"building": dict(record="home", address="River St 3", project="court")},
                      projects={"court": dict(label="Courtyard block", colour="#c3cacd", reference=None)})
        props = self.scene["buildings"]["features"][0]["properties"]
        props["activity"]["addresses"] = [{"label": "River St 3"}]
        facts = dict(year_built=dict(value=2022, status="Observed"), finish=dict(value="plaster", status="Observed"))
        props["fabric"].update(family="rendered", rule="recent-apartments-finish", variant="recent-apartment-building",
                               facts=facts, apartment_entrances=[[-3, 0]], wall_color="#e9e6df")
        for edit in (dict(address="River St 5"), dict(record="another")):
            scene = deepcopy(self.scene)
            study = deepcopy(finish)
            study["buildings"]["building"].update(edit)
            self.assertEqual(refine_apartments(scene, dict(profile(), finishes=study), {}), 1)
            self.assertEqual(scene["buildings"]["features"][0]["properties"]["fabric"]["wall_color"], "#e9e6df")
        self.assertEqual(refine_apartments(self.scene, dict(profile(), finishes=finish), {}), 1)
        self.assertEqual(props["fabric"]["facts"], facts)
        self.assertEqual(props["fabric"]["wall_color"], "#c3cacd")
        self.assertEqual(props["fabric"]["apartment_entrances"], [[-3, 0]])
        self.assertEqual(props["fabric"]["variant"], "court")

    def test_mapped_and_conflicting_records_take_priority(self):
        for extra in (dict(rule="renovation", family="rendered"), dict(variant="landmark"),
                      dict(wall_color="#f0f0f0"), dict(facts=dict(year_built=dict(value=1988))),
                      dict(facts=dict(floors=dict(value=6, conflict=True))),
                      dict(facts=dict(renovated=dict(value=True))),
                      dict(facts=dict(finish=dict(value="stone")))):
            scene = deepcopy(self.scene)
            scene["buildings"]["features"][0]["properties"]["fabric"].update(extra)
            self.assertEqual(refine_apartments(scene, profile(), {}), 0)

    def test_render_tile_keeps_paint_and_entrance_but_not_registry_or_project_links(self):
        from harness.scene_tiles import merge, split_feature

        feature = apartment()
        fabric = feature["properties"]["fabric"]
        fabric.update(family=FAMILY, modernReview=dict(record="home", reference="https://example.org"),
                      wall_color="#c3cacd", apartment_entrances=[[-3, 0]])
        render, rest = split_feature("buildings", feature)
        self.assertEqual(render["properties"]["fabric"], dict(family=FAMILY, roof="flat", wall_color="#c3cacd",
                                                            apartment_entrances=[[-3, 0]]))
        self.assertEqual(merge(render, rest), feature)
        fabric["family"] = "plaster"
        self.assertNotIn("wall_color", split_feature("buildings", feature)[0]["properties"]["fabric"])

    def test_signed_hosts_do_not_block_the_whole_district(self):
        config = {"business_signs": {"form": "city"}}
        sign = dict(properties=dict(host="building"))
        self.scene["business_signs"] = dict(features=[sign])
        self.assertEqual(refine_apartments(self.scene, profile(), config), 0)
        sign["properties"]["host"] = "other"
        self.assertEqual(refine_apartments(self.scene, profile(), config), 1)

    def test_cross_district_owner_is_unique_after_removal_but_not_restoration(self):
        summaries = [dict(id="east", properties={"kept": apartment()["properties"]}),
                     dict(id="west", properties={"twin": apartment()["properties"]})]
        removed = {"west": {"twin": "duplicate"}}
        self.assertIsNone(atlas_profile(None, summaries, {}, {}))
        self.assertEqual(atlas_profile(profile(), summaries, {}, {})["records"], {})
        self.assertEqual(atlas_profile(profile(), summaries, removed, {})["records"], profile()["records"])
        restored = {"west": {"twin": apartment("twin")}}
        self.assertEqual(atlas_profile(profile(), summaries, removed, restored)["records"], {})


class ModernSourceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.homes = self.root / "residential.csv"
        self.points = self.root / "points.zip"
        self.row = dict(sav_kodas="13", obj_kodas="home", atnaujinimo_laikas="2025-09-12T10:00:00",
                        statybos_pradzios_metai="2021", statybos_pabaigos_metai="2022",
                        aukstu_skaicius="6.0", baigtumo_procentas="100", obje_tipas="20",
                        rekonstravimo_pradzios_metai="", rekonstravimo_pabaigos_metai="")
        self.point = dict(sav_kodas=13, unikalus_nr="home", pask_tipas=140, aukstu_skaicius=6,
                          obje_tipas=20, formavimo_data="2026-12-01")

    def write(self, records, points):
        with self.homes.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=self.row)
            writer.writeheader()
            writer.writerows(records)
        data = dict(crs={"properties": {"name": "EPSG:3346"}}, features=[
            dict(properties=p, geometry=dict(type="Point", coordinates=[X, Y])) for p in points])
        with ZipFile(self.points, "w") as archive:
            archive.writestr("points.json", json.dumps(data))

    def test_reproducible_exact_join_excludes_duplicates_and_unfinished_or_renovated_buildings(self):
        rows, points = [self.row], [self.point]
        for i, change in enumerate((dict(baigtumo_procentas="96"), dict(rekonstravimo_pabaigos_metai="2024"),
                                    dict(rekonstravimo_pradzios_metai="2024"), dict(aukstu_skaicius="7.0"),
                                    dict(statybos_pabaigos_metai="2009"),
                                    dict(obje_tipas="24"), dict(statybos_pradzios_metai="2023"))):
            key = str(i)
            rows.append(dict(self.row, obj_kodas=key, **change))
            points.append(dict(self.point, unikalus_nr=key))
        rows.extend([dict(self.row, obj_kodas="duplicate")] * 2 + [dict(self.row, obj_kodas="repeated")])
        points.extend([dict(self.point, unikalus_nr="duplicate")] + [dict(self.point, unikalus_nr="repeated")] * 2)
        self.write(rows, points)
        result = derive(self.homes, self.points)
        self.assertEqual(result["records"], profile()["records"])
        self.assertEqual(result["source"]["sha256"], sha256(self.homes.read_bytes()).hexdigest())
        self.assertEqual(result, derive(self.homes, self.points))

    def test_old_engine_gate_and_current_register_revalidation(self):
        self.write([self.row], [self.point])
        index = derive(self.homes, self.points)
        (self.root / "index.json").write_text(json.dumps(index), encoding="utf-8")
        ctx = SimpleNamespace(records={REGISTER_KEY: {"sha256": index["registry"]["sha256"]}},
                              reference=lambda name: self.root / name,
                              fetch=lambda key, url: self.points)
        palettes = {}
        with patch.dict(sys.modules, {"harness.city_classify": SimpleNamespace(WALL_PALETTES=palettes),
                                      "harness.buildings": SimpleNamespace(REGISTRY_ZIP=POINTS)}):
            self.assertIsNone(load_profile(ctx, "index.json"))
            palettes[FAMILY] = ["#f1f1f1"]
            self.assertEqual(load_profile(ctx, "index.json")["records"], index["records"])
            with self.assertRaises(FileNotFoundError):
                load_profile(ctx, "missing.json")
            for points in ([self.point, self.point], [dict(self.point, pask_tipas=224)],
                           [dict(self.point, aukstu_skaicius=4)]):
                self.write([self.row], points)
                ctx.records[REGISTER_KEY]["sha256"] = sha256(self.points.read_bytes()).hexdigest()
                self.assertEqual(load_profile(ctx, "index.json")["records"], {})

    def test_a_second_point_outside_the_purpose_classifier_still_blocks_a_match(self):
        utility = dict(self.point, unikalus_nr="utility", pask_tipas=590, aukstu_skaicius=0)
        self.write([self.row], [self.point, utility])
        index = with_registry(derive(self.homes, self.points), self.points)
        self.assertIn("home", index["records"])
        scene = dict(buildings=dict(features=[apartment()]), metrics={})
        self.assertEqual(apply_modern_residential(scene, index), 0)

    def test_shipped_profile_and_seam_policy(self):
        configs = Path(__file__).resolve().parents[1] / "configs"
        atlas = json.loads((configs / "vilnius.json").read_bytes())
        activity = json.loads((configs / "vilnius-building-activity.json").read_bytes())
        self.assertEqual(atlas["modern_residential_file"], activity["modern_residential_file"])
        for use in ("residential", "mixed"):
            self.assertIn(FAMILY, atlas["detail_seams"]["facade_fit"]["use_families"][use])
        index = json.loads((configs / atlas["modern_residential_file"]).read_bytes())
        self.assertTrue(index["records"])
        self.assertEqual(atlas["modern_finishes_file"], activity["modern_finishes_file"])
        finishes = json.loads((configs / atlas["modern_finishes_file"]).read_bytes())
        for entry in finishes["buildings"].values():
            self.assertIn(entry["record"], index["records"])
            self.assertIn(entry["project"], finishes["projects"])
        for key, (year, floors, x, y) in index["records"].items():
            self.assertTrue(key.isdecimal() and len(key) == 12)
            self.assertTrue(2010 <= year <= int(index["source"]["date"][:4]))
            self.assertTrue(4 <= floors <= 100 and 550000 < x < 610000 and 6000000 < y < 6100000)
