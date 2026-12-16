import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from shapely.geometry import box

from harness import city_facts as cf

FIXTURES = Path(__file__).parent / "fixtures" / "city-facts"


def own(label, source="rc-addresses"):
    return cf.fact(label, "Observed", source, "2026-12-01", "register point inside exactly one footprint")


class AddressJoinTest(unittest.TestCase):
    def test_touching_footprint_inherits_and_outbuilding_gets_beside(self):
        shapes = [box(0, 0, 10, 10), box(10.3, 0, 20, 10), box(30, 0, 34, 4), box(100, 100, 110, 110)]
        addresses = [own("Architektų g. 2"), None, None, None]
        outs = [None, None, cf.outbuilding({"building_type": "garages"}, 16, "2026-12-04"), None]
        inherited, beside = cf.join_addresses(shapes, addresses, outs, ["a", "b", "c", "d"])
        self.assertEqual(inherited[1]["value"], "Architektų g. 2")
        self.assertEqual(inherited[1]["status"], "Derived")
        self.assertEqual(inherited[1]["via"], "a")
        self.assertIn("method", inherited[1])
        self.assertIsNone(inherited[2], "an outbuilding never inherits an address")
        self.assertEqual(beside[2]["value"], {"address": "Architektų g. 2", "id": "b", "distance_m": 10})
        self.assertIsNone(inherited[3])
        self.assertIsNone(beside[3], "nothing addressed within 25 m")

    def test_gap_over_half_a_metre_does_not_inherit(self):
        shapes = [box(0, 0, 10, 10), box(10.6, 0, 20, 10)]
        inherited, beside = cf.join_addresses(shapes, [own("A g. 1"), None], [None, None], ["a", "b"])
        self.assertIsNone(inherited[1])
        self.assertEqual(beside[1]["value"]["address"], "A g. 1")

    def test_inheritance_is_one_hop_and_prefers_the_longest_shared_edge(self):
        shapes = [box(0, 0, 2, 2), box(0, 2.2, 10, 12), box(10.2, 2, 12, 12), box(0, 12.2, 9, 20)]
        addresses = [own("Short g. 1"), None, own("Long g. 9"), None]
        inherited, beside = cf.join_addresses(shapes, addresses, [None] * 4, list("abcd"))
        self.assertEqual(inherited[1]["value"], "Long g. 9", "the 10 m shared edge beats the 2 m one")
        self.assertIsNone(inherited[3], "no chain through an inherited address")
        self.assertEqual(beside[3]["value"]["id"], "b")

    def test_outbuilding_rules(self):
        self.assertEqual(cf.outbuilding({"building_type": "shed"}, 300, "d")["value"], {"reason": "shed"})
        self.assertEqual(cf.outbuilding({"activity": {"mappedType": "kiosk"}}, 300, "d")["value"]["reason"], "kiosk")
        small = cf.outbuilding({"building_type": "apartments"}, 41.94, "d")
        self.assertEqual(small["value"], {"reason": "area", "area_m2": 41.9})
        self.assertEqual(small["status"], "Derived")
        self.assertIsNone(cf.outbuilding({"building_type": "apartments"}, 60, "d"))

    def test_street_of_address_label(self):
        names = {"Architektų g.", "Vilniaus g.", "Didžioji Vilniaus g."}
        self.assertEqual(cf.street_of("Architektų g. 10A", names), "Architektų g.")
        self.assertEqual(cf.street_of("Didžioji Vilniaus g. 3 K2", names), "Didžioji Vilniaus g.")
        self.assertIsNone(cf.street_of("Nowhere 5", names))


class CheckTest(unittest.TestCase):
    sources = {"osm": {}, "gtfs": {}}

    def check(self, record, ids=("building-osm-way-1",)):
        tiles = {(0, 0): {"building-osm-way-1": record}}
        return cf.check_bundle(tiles, {}, {}, {"districts": {}, "city": {}}, self.sources,
                               ids if isinstance(ids, dict) else set(ids))

    def test_clean_fact_passes(self):
        self.assertEqual(self.check({"name": cf.fact("X", "Observed", "osm", "2026-12-04")}), [])

    def test_failures(self):
        cases = {
            "no source": {"name": {"value": "X", "status": "Observed", "date": "2026-12-04"}},
            "not in sources.json": {"name": cf.fact("X", "Observed", "wikidata", "2026-12-04")},
            "without a method": {"street": cf.fact({"name": "A g."}, "Derived", "osm", "2026-12-04")},
            "not in the vocabulary": {"colour": cf.fact("red", "Observed", "osm", "2026-12-04")},
            "status": {"name": cf.fact("X", "Guessed", "osm", "2026-12-04")},
            "no date": {"name": {"value": "X", "status": "Observed", "source": "osm"}},
            "over 300": {"story": cf.fact({"text": "x" * 301}, "Observed", "osm", "2026-12-04")},
        }
        for expected, record in cases.items():
            with self.subTest(expected):
                problems = self.check(record)
                self.assertTrue(any(expected in p for p in problems), problems)

    def test_thing_in_the_wrong_tile(self):
        problems = self.check({"name": cf.fact("X", "Observed", "osm", "2026-12-04")},
                              ids={"building-osm-way-1": (3, 4)})
        self.assertTrue(any("the scene draws it in (3, 4)" in p for p in problems), problems)
        self.assertEqual(self.check({"name": cf.fact("X", "Observed", "osm", "d")},
                                    ids={"building-osm-way-1": (0, 0)}), [])

    def test_unresolved_id(self):
        problems = self.check({"name": cf.fact("X", "Observed", "osm", "2026-12-04")}, ids=())
        self.assertTrue(any("does not resolve" in p for p in problems))

    def test_streets_routes_and_city_are_checked(self):
        problems = cf.check_bundle({}, {(0, 0): {"A g.": {"length_m": cf.fact(10, "Derived", "osm", "d")}}},
                                   {"r": {"trips": cf.fact(5, "Derived", "gtfs", "d", "trips")}},
                                   {"districts": {"D": {"addresses": cf.fact(1, "Derived", "x", "d", "m")}},
                                    "city": {"weather": cf.fact(1, "Observed", "osm", "d")}},
                                   self.sources, set())
        self.assertEqual(len([p for p in problems if "without a method" in p]), 1)
        self.assertTrue(any("source x" in p for p in problems))
        self.assertTrue(any("weather" in p for p in problems))


class DiffTest(unittest.TestCase):
    def flat(self, n, changed=0, removed=0):
        out = {}
        for i in range(n - removed):
            out[("building.address", f"b{i}")] = json.dumps(f"A g. {i}" if i >= changed else f"B g. {i}")
        return out

    def test_share_and_gate(self):
        before = self.flat(100)
        small = cf.diff(before, self.flat(100, changed=5), {"osm": {"sha256": "1"}}, {"osm": {"sha256": "2"}})
        self.assertEqual(small["per_kind"]["building.address"]["changed"], 5)
        self.assertEqual(small["over_limit"], [])
        self.assertEqual(small["changed_sources"], ["osm"])
        big = cf.diff(before, self.flat(100, changed=4, removed=3), {}, {})
        self.assertEqual(big["per_kind"]["building.address"]["changed_share"], 0.07)
        self.assertEqual(big["over_limit"], ["building.address"])
        self.assertEqual(big["ids_gone"], ["b97", "b98", "b99"])
        self.assertEqual(len(big["largest"]), 7)

    def test_flatten_covers_every_section(self):
        flat = cf.flatten({(0, 0): {"building-osm-way-1": {"name": cf.fact("X", "Observed", "osm", "d")}}},
                          {(0, 0): {"A g.": {"addresses": cf.fact(3, "Derived", "osm", "d", "m")}}},
                          {"r1": {"trips": cf.fact(9, "Derived", "gtfs", "d", "m")}},
                          {"districts": {"D": {"streets": cf.fact(2, "Derived", "osm", "d", "m")}},
                           "city": {"trips": cf.fact(9, "Derived", "gtfs", "d", "m")}})
        self.assertEqual(sorted(k for k, _ in flat), ["building.name", "city.trips", "district.streets",
                                                       "route.trips", "street.addresses"])


class CuratedTest(unittest.TestCase):
    def test_synthetic_fixture_overrides_and_places_a_curiosity(self):
        details = json.loads((FIXTURES / "details-synthetic.json").read_text())
        curiosities = json.loads((FIXTURES / "curiosities-synthetic.json").read_text())
        things = {(0, 0): {"building-osm-way-1": {"state": cf.fact("unused", "Observed", "osm", "2026-12-04")}}}
        sources = cf.Sources(tempfile.gettempdir())
        sources.entries.update(osm={}, gtfs={})
        frame = cf.Frame([25.255, 54.7], 500)
        things[(0, 0)]["building-osm-way-1"]["inception"] = cf.fact({"year": 1387, "precision": "year"}, "Observed",
                                                                    "wikidata", "2026-12-10", record="Q1")
        sources.entries["wikidata"] = {}
        rekeyed = []
        overrides, problems, placed = cf.merge_curated(
            things, {"building-osm-way-1": (0, 0)},
            ((details, FIXTURES / "details-synthetic.json"), (curiosities, FIXTURES / "curiosities-synthetic.json")),
            frame, sources, "test", {"building-osm-way-2": "building-osm-way-1"}, rekeyed)
        self.assertEqual(problems, [])
        self.assertEqual(placed, 1)
        self.assertEqual(rekeyed, [{"curated_id": "building-osm-way-2", "now": "building-osm-way-1",
                                    "keys": ["inception"]}])
        by_key = {o["key"]: o for o in overrides}
        self.assertEqual(by_key["state"]["automatic"]["value"], "unused")
        self.assertEqual(by_key["inception"]["automatic"]["value"]["year"], 1387, "the Wikidata value stays in the report")
        self.assertEqual(things[(0, 0)]["building-osm-way-1"]["inception"]["value"]["year"], 1901)
        self.assertEqual(things[(0, 0)]["building-osm-way-1"]["state"]["value"], "abandoned")
        tile = frame.cell(*curiosities["features"][0]["anchor"])
        self.assertIn("synthetic-curiosity-1", things[tile])
        problems = cf.check_bundle(things, {}, {}, {"districts": {}, "city": {}}, sources.entries,
                                   {"building-osm-way-1"})
        self.assertEqual(problems, [])

    def test_unresolved_curated_id_is_a_problem(self):
        sources = cf.Sources(tempfile.gettempdir())
        doc = {"things": {"building-osm-way-404": {"state": cf.fact("x", "Observed", "osm", "d")}}}
        _, problems, _ = cf.merge_curated({}, {}, ((doc, FIXTURES / "details-synthetic.json"), ({}, None)),
                                          cf.Frame([25.255, 54.7], 500), sources, "test",
                                          {"building-osm-way-2": "building-osm-way-1"})
        self.assertTrue(any("does not resolve in the scene and has no twin alias" in p for p in problems))

    def test_alias_chain_to_an_unknown_id_is_a_problem(self):
        sources = cf.Sources(tempfile.gettempdir())
        doc = {"things": {"building-osm-way-2": {"state": cf.fact("x", "Observed", "osm", "d")}}}
        _, problems, _ = cf.merge_curated({}, {"building-osm-way-9": (0, 0)},
                                          ((doc, FIXTURES / "details-synthetic.json"), ({}, None)),
                                          cf.Frame([25.255, 54.7], 500), sources, "test",
                                          {"building-osm-way-2": "building-osm-way-3"})
        self.assertEqual(len(problems), 1)

    def test_shipped_curated_files_are_empty(self):
        root = Path(__file__).resolve().parents[1] / "configs"
        self.assertEqual(json.loads((root / "vilnius-details.json").read_text())["things"], {})
        self.assertEqual(json.loads((root / "vilnius-curiosities.json").read_text())["features"], [])


class BundleTest(unittest.TestCase):
    def bundle(self):
        tiles = {(0, 0): {"building-osm-way-1": {"name": cf.fact("Č", "Observed", "osm", "2026-12-04")}},
                 (-1, 2): {"osm-node-5-platform-0": {"name": cf.fact("Stotis", "Observed", "gtfs", "2026-12-04")}}}
        streets = {(0, 0): {"A g.": {"addresses": cf.fact(3, "Derived", "osm", "d", "m")}}}
        city = {"districts": {}, "city": {"trips": cf.fact(9, "Derived", "gtfs", "d", "m")}}
        return tiles, streets, {}, city, {"osm": {"sha256": "1"}, "gtfs": {"sha256": "2"}}

    def test_rewrite_is_byte_identical_and_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "facts"
            base = dict(area="t", built=dict(command="x", sources_date="2026-12-04"), scene={}, service_date="d")
            cf.write_bundle(out, base, *self.bundle())
            first = {p.name: p.read_bytes() for p in out.iterdir()}
            cf.write_bundle(out, base, *self.bundle())
            self.assertEqual(first, {p.name: p.read_bytes() for p in out.iterdir()})
            manifest, tiles, streets, routes, city, sources = cf.read_bundle(out)
            self.assertEqual(sorted(manifest["tiles"]), ["-1,2", "0,0"])
            self.assertEqual(tiles[(0, 0)]["building-osm-way-1"]["name"]["value"], "Č")
            (out / manifest["tiles"]["0,0"]["file"]).write_text("{}")
            with self.assertRaises(ValueError):
                cf.read_bundle(out)

    def test_pointer_in_the_built_scene_keeps_the_scene_digest_and_is_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scene = root / "vilnius-tiles" / "scene.json"
            scene.parent.mkdir()
            scene.write_bytes(cf.scene_encoded({"version": 3, "tiles": []}))
            before = cf.scene_digest(scene)
            self.assertEqual(before, hashlib.sha256(scene.read_bytes()).hexdigest())
            out = root / "vilnius-facts"
            out.mkdir()
            data = b'{"version":1}\n'
            (out / "manifest.json").write_bytes(data)
            self.assertIn("no facts pointer", cf.pointer_problems(scene, out)[0])
            pointer = cf.write_pointer(scene, out, data, "2026-12-04")
            self.assertEqual(pointer["file"], "../vilnius-facts/manifest.json")
            self.assertEqual(cf.scene_digest(scene), before)
            self.assertEqual(cf.pointer_problems(scene, out), [])
            (out / "manifest.json").write_bytes(b'{"version":2}\n')
            self.assertIn("stale", cf.pointer_problems(scene, out)[0])
            other = root / "other-facts"
            other.mkdir()
            (other / "manifest.json").write_bytes(data)
            self.assertIn("does not lead", cf.pointer_problems(scene, other)[0])


class StreetKeyTest(unittest.TestCase):
    def test_shared_name_resolves_to_the_nearest_street(self):
        keys = cf.StreetKeys("Vilnius")
        for x in range(5):
            keys.add("rc-1", "Vilniaus g.", "Vilnius", (x * 10.0, 0.0), "1")
            keys.add("rc-2", "Vilniaus g.", "Grigiškės", (5000 + x * 10.0, 0.0), "2")
        keys.add("rc-3", "Kryžiokų g.", "Vilnius", (0.0, 300.0), "3")
        keys.finish()
        self.assertEqual(keys.resolve("Vilniaus g.", (30, 5)), "rc-1")
        self.assertEqual(keys.resolve("Vilniaus g.", (4900, 5)), "rc-2")
        self.assertEqual(keys.resolve("Kryžiokų g.", (9000, 9000)), "rc-3")
        self.assertEqual(keys.resolve("Naujoji g.", (0, 0)), "osm-Naujoji g.|Vilnius")
        self.assertEqual(keys.name_of["osm-Naujoji g.|Vilnius"], "Naujoji g.")


class ServiceTest(unittest.TestCase):
    def timetable(self, night=None):
        tt = cf.Timetable.__new__(cf.Timetable)
        tt.routes = {"vilnius_bus_1": {"route_short_name": "1", "route_type": "3"},
                     "vilnius_nightbus_N1": {"route_short_name": "N1", "route_type": "3"}}
        tt.trips = {"a": {"route_id": "vilnius_bus_1"}, "b": {"route_id": "vilnius_bus_1"},
                    "n": {"route_id": "vilnius_nightbus_N1"}}
        tt.times = {"a": [(1, "s", 0, 5 * 3600)], "b": [(1, "s", 0, 24 * 3600 + 600)],
                    "n": [(1, "s", 0, 27 * 3600)]}
        return tt

    def apply(self, tt, night):
        tt.night_rule, tt.is_night = cf.night_flags(tt.trips, tt.times, night)
        return tt

    def test_split_by_route_naming(self):
        tt = self.apply(self.timetable(), {"route_id_contains": "_nightbus_"})
        split = cf.service_split([(5 * 3600, "a"), (24 * 3600 + 600, "b"), (27 * 3600, "n")], tt)
        self.assertEqual(split["day"], {"first": "05:00", "last": "00:10", "trips": 2, "last_after_midnight": True})
        self.assertEqual(split["night"], {"first": "03:00", "last": "03:00", "trips": 1, "routes": {"bus": ["N1"]}})

    def test_split_by_hour_window(self):
        tt = self.apply(self.timetable(), {})
        self.assertEqual(tt.is_night, {"a": False, "b": False, "n": True})


class AliasAndTagTest(unittest.TestCase):
    def test_aliases_from_ownership_receipts(self):
        from harness.city_facts_sources import load_aliases, resolve_alias
        with tempfile.TemporaryDirectory() as directory:
            receipt = {"building_ownership": {"removed": [
                {"id": "building-osm-way-5", "owner_id": "building-osm-way-5", "reason": "same id, centroid owner"},
                {"id": "building-grpk-x", "owner_id": "building-osm-way-6", "reason": "twin under another id"}]}}
            (Path(directory) / "sources-a-1.json").write_text(json.dumps(receipt))
            (Path(directory) / "sources-b-2.json").write_text(json.dumps({"scene": "no ownership"}))
            aliases, info = load_aliases(directory)
        self.assertEqual(aliases, {"building-grpk-x": "building-osm-way-6"})
        self.assertEqual((info["receipts"], info["aliases"]), (1, 1))
        self.assertEqual(resolve_alias("building-grpk-x", aliases, {"building-osm-way-6"}), "building-osm-way-6")
        self.assertIsNone(resolve_alias("building-grpk-x", aliases, set()))

    def test_tag_facts(self):
        from harness.city_facts_sources import tag_value_facts
        tags = cf.interesting_tags({"amenity": "place_of_worship", "religion": "christian", "wikidata": "Q1;Q2",
                                    "ref:lt:kpd": "1234", "disused:shop": "bakery", "highway": "x"})
        self.assertNotIn("highway", tags)
        facts = tag_value_facts(tags, "way/1", "2026-12-03", cf.fact)
        self.assertEqual(facts["wikidata"]["value"], "Q1")
        self.assertEqual(facts["kpd_ref"]["value"], "1234")
        self.assertEqual(facts["lifecycle"]["value"], {"disused:shop": "bakery"})
        self.assertIsNone(cf.interesting_tags({"amenity": "bench"}))

    def test_supplemental_entity_is_link_only_and_bound_to_the_requested_id(self):
        from harness.city_facts_sources import entity_links
        entity = {"id": "Q1", "labels": {"lt": {"value": "Name"}}, "claims": {"P571": [{}]},
                  "sitelinks": {"enwiki": {"url": "https://en.wikipedia.org/wiki/Example"},
                                "ltwiki": {"url": "https://invalid.test/"}}}
        item = entity_links(entity, "Q1")
        self.assertEqual(item["wikipedia"], {"en": "https://en.wikipedia.org/wiki/Example"})
        self.assertFalse(item["inception"])
        with self.assertRaises(ValueError):
            entity_links(entity, "Q2")

    def test_supplemental_wikidata_batches_preserve_previous_queries(self):
        from harness.city_facts_sources import wikidata_batches
        existing = [f"Q{i}" for i in range(10, 112)]
        previous = list(wikidata_batches(existing))
        self.assertEqual(list(map(len, previous)), [100, 2])
        result = list(wikidata_batches(["Q2", "Q1", *existing, "Q2"], ["Q1", "Q2", "Q3"]))
        self.assertEqual(result, previous + [["Q1", "Q2"]])
        self.assertEqual(list(wikidata_batches(existing, ["Q1"])), previous)
        with self.assertRaises(ValueError):
            list(wikidata_batches(["Q1"], ["bad"]))

    def test_wikidata_rows_and_the_old_building_rule(self):
        from harness.city_facts_sources import parse_rows, wikidata_facts
        uri = "http://www.wikidata.org/entity/"
        rows = [{"item": {"value": uri + "Q7"}, "itemLabel": {"value": "Cathedral"},
                 "inception": {"type": "literal", "value": "1387-01-01T00:00:00Z"}, "prec": {"value": "9"},
                 "architect": {"value": uri + "Q8"}, "architectLabel": {"value": "Laurynas Gucevičius"},
                 "en": {"value": "https://en.wikipedia.org/wiki/Vilnius_Cathedral"}},
                {"item": {"value": uri + "Q7"}, "inception": {"type": "literal", "value": "1783-01-01T00:00:00Z"},
                 "prec": {"value": "9"}, "style": {"value": uri + "Q9"}, "styleLabel": {"value": "Q9"}}]
        items = {}
        parse_rows(rows, items)
        facts, held = wikidata_facts("Q7", items["Q7"], "2026-12-10", cf.fact, kind="building")
        self.assertNotIn("inception", facts)
        self.assertEqual(held["inception"], {"year": 1387, "precision": "year", "values": 2})
        self.assertEqual(facts["architect"]["value"], [{"id": "Q8", "label": "Laurynas Gucevičius"}])
        self.assertNotIn("style", facts, "an unlabelled value is not shown")
        self.assertEqual(facts["wikipedia"]["value"], {"en": "https://en.wikipedia.org/wiki/Vilnius_Cathedral"})
        monument, held = wikidata_facts("Q7", items["Q7"], "2026-12-10", cf.fact, kind="monument")
        self.assertEqual(monument["inception"]["value"]["year"], 1387)
        self.assertIsNone(held)
        parse_rows([{"item": {"value": uri + "Q10"}, "org": {"value": "true"},
                     "inception": {"type": "literal", "value": "1940-01-01T00:00:00Z"}, "prec": {"value": "9"}}], items)
        facts, held = wikidata_facts("Q10", items["Q10"], "2026-12-10", cf.fact, kind="building")
        self.assertNotIn("inception", facts)
        self.assertIn("organisation", held["reason"])


class RankTest(unittest.TestCase):
    def test_ties_share_a_position(self):
        values = {"a": 5, "b": 9, "c": 5, "d": 1}
        rank = cf.ranked(values, lambda k: values[k], set_name="s", by="v", label=lambda k: k)
        self.assertEqual(rank["b"]["position"], 1)
        self.assertEqual((rank["a"]["position"], rank["c"]["position"]), (2, 2))
        self.assertEqual(rank["d"]["position"], 4)
        self.assertEqual(rank["d"]["leader"], {"name": "b", "value": 9})


if __name__ == "__main__":
    unittest.main()
