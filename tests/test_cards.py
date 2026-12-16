import unittest

from harness.cards import editorial, terrain_at


class CardTests(unittest.TestCase):
    def setUp(self):
        self.profile = {"stories": [{"host": "a", "lines": [["Here", "Once a gallery.", "museum", "tower"]]}],
                        "sources": {"museum": {"name": "Museum", "url": "https://museum.example/",
                                               "checked": "2026-12-15", "terms": "Original summary"}}}

    def test_resolved_link(self):
        story = editorial(self.profile, {"a"}, {"tower": [25, 54]})
        self.assertEqual(story["a"][0][3], [25, 54])

    def test_named_target_keeps_the_coordinate_pair(self):
        story = editorial(self.profile, {"a"}, {"tower": [25, 54]}, {"tower": "Bell Tower"})
        self.assertEqual(story["a"][0][3:], [[25, 54], "Bell Tower"])
        with self.assertRaises(ValueError):
            editorial(self.profile, {"a"}, {"tower": [25, 54]}, {})

    def test_reject_stale_target_or_subject(self):
        with self.assertRaises(ValueError):
            editorial(self.profile, {"a"}, {})
        with self.assertRaises(ValueError):
            editorial(self.profile, {"b"}, {"tower": [25, 54]})

    def test_duplicate_or_unattributed_copy(self):
        line = self.profile["stories"][0]["lines"][0]
        self.profile["stories"].append({"host": "b", "lines": [line]})
        with self.assertRaises(ValueError):
            editorial(self.profile, {"a", "b"}, {"tower": [25, 54]})
        self.profile["sources"].clear()
        with self.assertRaises(ValueError):
            editorial(self.profile, {"a", "b"}, {"tower": [25, 54]})

    def test_terrain_has_real_bounds(self):
        t = dict(columns=2, rows=2, bbox=[0, 0, 1, 1], elevations=[100, 120, 100, 120])
        self.assertEqual(terrain_at(t, .5, .5), 110)
        self.assertIsNone(terrain_at(t, 1.5, .5))
        self.assertIsNone(terrain_at({}, 0, 0))

    def test_pins_reject_drift_and_duplicate_copy(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from harness.cards import check_pins, local_clues
        from harness.city_facts import Metric

        pin = dict(name="Lake", clue="Its name means nameless.", feature="a", point=[25, 54])
        doc = dict(version=1, source="Survey", terms="Public", checked="2026-12-15", clues=[pin])
        with TemporaryDirectory() as path:
            filename = Path(path) / "clues.json"
            filename.write_text(json.dumps(doc))
            config, profile = {"_directory": path}, {"local_clues": filename.name}
            unmatched = local_clues(config, profile)
            feature = {"id": "a", "geometry": {"type": "Point", "coordinates": [25.001, 54]}}
            metric = Metric([25, 54])
            check_pins({"geography": [feature]}, unmatched, metric)
            self.assertIn("a", unmatched)
            feature["geometry"]["coordinates"] = [25, 54]
            check_pins({"geography": [feature]}, unmatched, metric)
            self.assertFalse(unmatched)
            doc["clues"].append(dict(pin, feature="b", name="River"))
            filename.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                local_clues(config, profile)

    def test_sparse_walk_crosses_tiles_and_keeps_stories(self):
        from harness.cards import diversify
        from harness.city_facts import Metric

        metric = Metric([25, 54])
        ids = ["a", "b", "c"]
        points = [(0, 0), (12, 0), (25, 0)]
        near = [[0, 1, 2]] * 3
        chosen = {"a": "a"}
        tiles = {0: {"a": {"story": ["Keep me"]}}, 1: {}}
        rows = {"a": (0, {}), "b": (1, {}), "c": (0, {})}
        clues = {k: dict(feature=k, name=k, point=[x, 54], clue="Look for " + k)
                 for k, x in [("far", 25.1), ("close", 25), ("lake", 25.01), ("park", 25.02)]}
        report = diversify(ids, points, near, chosen, tiles, rows, clues, metric)
        self.assertEqual(report, dict(groups=3, hosts=2, topics=2, minimum=3))
        self.assertEqual(tiles[0]["a"], {"story": ["Keep me"]})
        self.assertEqual({tiles[1]["b"]["feature"], tiles[0]["c"]["feature"]}, {"park", "lake"})
        self.assertEqual(diversify(ids, points, near, chosen, tiles, rows, clues, metric), {})

    def test_comparison_requires_two_consistent_pins(self):
        from harness.cards import clue_pins

        second = dict(feature="b", point=[25.1, 54], name="Hives")
        first = dict(feature="a", point=[25, 54], name="Bees", compare=second)
        self.assertEqual(clue_pins({"a": first}), {"a": first, "b": second})
        with self.assertRaises(ValueError):
            clue_pins({"a": first, "b": dict(second, point=[25.2, 54])})
        with self.assertRaises(ValueError):
            clue_pins({"a": dict(first, compare=first)})

    def test_new_topics_do_not_reduce_an_overlapping_walk(self):
        from harness.cards import enrich_walks
        from harness.city_facts import Metric

        ids = list("abcdef")
        rows = {k: (0, {}) for k in ids}
        tiles = {0: {"c": {"story": ["Keep"]}, "d": {"clue": "Old"}, "e": {"story": ["Hives"]}}}
        walks = [[0, 1, 2, 3], [0, 4, 5]]
        chosen = dict(a="A", b="A", c="B", d="B", e="Hives", f="F")
        clues = {"h": dict(feature="h", name="Hives", point=[25.01, 54], clue="Compare the bees.",
                            compare=dict(feature="bee", point=[25.011, 54], name="Bees"))}
        result = enrich_walks(ids, [(0, 0)] * 6, walks, chosen, tiles, rows, clues, Metric([25, 54]), starting_topics=2)
        self.assertEqual(result["after"], {3: 1})
        self.assertEqual(chosen, dict(a="A", b="Hives", c="B", d="B", e="Hives", f="F"))
        self.assertEqual(tiles[0]["b"]["compare"], [25.011, 54])
        self.assertEqual(tiles[0]["b"]["compareName"], "Bees")
        self.assertEqual(tiles[0]["d"], {"clue": "Old"})

    def test_related_lanes_yield_to_another_subject(self):
        from harness.cards import enrich_walks
        from harness.city_facts import Metric

        ids = ["a", "b", "c"]
        chosen = {"a": "First", "b": "Square", "c": "Square"}
        tiles = {0: {"a": {"clue": "Old"}, "b": {"story": ["Keep"]}}}
        clues = {"one": dict(feature="one", name="First", point=[25.001, 54], theme="lanes", clue="One"),
                 "two": dict(feature="two", name="Second", point=[25.002, 54], theme="lanes", clue="Two"),
                 "lake": dict(feature="lake", name="Lake", point=[25.01, 54], clue="Swans")}
        enrich_walks(ids, [(0, 0)] * 3, [[0, 1, 2]], chosen, tiles,
                     {k: (0, {}) for k in ids}, clues, Metric([25, 54]), starting_topics=2)
        self.assertEqual(chosen["c"], "Lake")

    def test_three_topics_keep_earlier_clues_and_preserve_the_link_to_a_ride(self):
        from harness.cards import enrich_walks
        from harness.city_facts import Metric

        ids = ["a", "b", "c", "d"]
        chosen = dict(a="Cinema", b="Museum", c="Park", d="Park")
        rows = {k: (0, {}) for k in ids}
        ride = ["121", "bus", "x"]
        tiles = {0: {"a": {"story": ["Keep"]}, "b": {"clue": "Old"},
                     "c": {"ride": ride}, "d": {"ride": ride}}}
        clues = {"g": dict(feature="g", name="Garden", point=[25.001, 54], clue="Compare the lanes.")}
        args = (ids, [(0, 0)] * 4, [[0, 1, 2, 3]], chosen, tiles, rows, clues, Metric([25, 54]))
        self.assertEqual(enrich_walks(*args, starting_topics=2), {})
        self.assertEqual(enrich_walks(*args, starting_topics=3)["after"], {4: 1})
        self.assertEqual(tiles[0]["c"]["ride"], ride)
        self.assertEqual(tiles[0]["c"]["place"][0], "Garden")
        self.assertEqual(tiles[0]["b"], {"clue": "Old"})
        self.assertEqual(tiles[0]["a"], {"story": ["Keep"]})

    def test_area_change_caught_even_at_same_centre(self):
        from harness.cards import check_pins
        from harness.city_facts import Metric
        from shapely.geometry import box, mapping

        metric = Metric([25, 54])
        small = box(24.9999, 53.9999, 25.0001, 54.0001)
        pin = dict(point=[25, 54], area_m2=round(metric.geometry(small).area))
        unmatched = {"lake": pin}
        tile = {"geography": [{"id": "lake", "geometry": mapping(small)}]}
        check_pins(tile, unmatched, metric)
        self.assertFalse(unmatched)
        tile["geography"][0]["geometry"] = mapping(box(24.9998, 53.9999, 25.0002, 54.0001))
        with self.assertRaisesRegex(ValueError, "Clue area changed"):
            check_pins(tile, {"lake": pin}, metric)

    def test_relief_uses_the_two_destinations_and_rounds_the_difference(self):
        from harness.cards import clue_card, resolve_relief

        entry = dict(feature="a", name="School", point=[25, 54], clue="The stream is {relief}.",
                     compare=dict(feature="b", point=[25.01, 54]))
        for end, expected in ((155, "about 45 m lower"), (242, "about 40 m higher")):
            resolved = resolve_relief(entry, {(25, 54): 201, (25.01, 54): end})
            card = clue_card(resolved, 250, 1)
            self.assertEqual(card["clue"], f"The stream is {expected}.")
            self.assertEqual(card["groundChange"], -45 if end == 155 else 40)
        self.assertIn("{relief}", entry["clue"])

    def test_relief_requires_two_known_points_and_a_meaningful_change(self):
        from harness.cards import resolve_relief

        entry = dict(feature="a", point=[25, 54], clue="The lake is {relief}.")
        with self.assertRaises(ValueError):
            resolve_relief(entry, {})
        entry["compare"] = dict(feature="b", point=[25.01, 54])
        for end in (None, 191):
            with self.assertRaises(ValueError):
                resolve_relief(entry, {(25, 54): 200, (25.01, 54): end})
        with self.assertRaisesRegex(ValueError, "Long terrain clue"):
            resolve_relief(dict(entry, clue="a" * 70 + "{relief}"), {(25, 54): 200, (25.01, 54): 150})

    def test_four_topic_pass_keeps_prior_clues_and_old_direct_rides(self):
        from harness.cards import enrich_walks
        from harness.city_facts import Metric

        ids = list("abcde")
        topics = dict(zip(ids, ["Market", "Hill", "Lake", "Park", "Park"]))
        tiles = {0: {"a": {"story": ["Known"]}, "b": {"clue": "Hill"}, "c": {"clue": "Lake"},
                     "d": {"ride": ["7", "bus", "x"]}, "e": {"place": ["Park"]}}}
        clues = {"g": dict(feature="g", name="Garden", point=[25.001, 54], clue="Find the garden.")}
        args = (ids, [(0, 0)] * 5, [list(range(5))], topics, tiles, {k: (0, {}) for k in ids}, clues,
                Metric([25, 54]))
        self.assertEqual(enrich_walks(*args, starting_topics=3), {})
        self.assertEqual(enrich_walks(*args, starting_topics=4)["after"], {5: 1})
        self.assertEqual(tiles[0]["e"]["clue"], "Find the garden.")
        self.assertEqual(tiles[0]["d"], {"ride": ["7", "bus", "x"]})
        self.assertEqual(tiles[0]["b"], {"clue": "Hill"})

    def test_building_counts_are_independent_circles_on_the_same_city_index(self):
        from scipy.spatial import cKDTree
        from harness.cards import clue_card, resolve_counts
        from harness.city_facts import Metric

        metric = Metric([25, 54])
        centres = cKDTree([(0, 0), (100, 0), (101, 0), (155, 0)])
        pin = dict(feature="x", name="School", point=[25, 54], clue="Compare {here} with {there}.",
                   compare=dict(feature="y", point=[25 + 150 / metric.sx, 54]))
        resolved = resolve_counts(pin, centres, metric)
        card = clue_card(resolved, 120, 0)
        self.assertEqual(card["buildingCounts"], [2, 3])
        self.assertEqual(card["clue"], "Compare 2 with 3.")
        self.assertIn("{here}", pin["clue"])
        for bad in [dict(pin, clue="Only {here}"), dict(pin, compare=None)]:
            with self.assertRaises(ValueError):
                resolve_counts(bad, centres, metric)
        with self.assertRaisesRegex(ValueError, "no longer differ"):
            resolve_counts(pin, cKDTree([(75, 0)]), metric)

    def test_fifth_pass_can_extend_a_duplicate_but_must_retain_the_original_pin(self):
        from harness.cards import enrich_walks
        from harness.city_facts import Metric

        ids = list("abcdef")
        chosen = dict(zip(ids, ["Stream", "Stream", "A", "B", "C", "D"]))
        old = dict(feature="s", place=["Stream", 25.002, 54], clue="Find the water.")
        cards = {0: {k: (old if k in "ab" else {"story": [k]}) for k in ids}}
        pair = dict(feature="p", name="Path", point=[25.001, 54], clue="Compare the stream.",
                    compare=dict(feature="s", point=[25.002, 54]), from_topics=5)
        args = (ids, [(0, 0)] * 6, [list(range(6))], chosen, cards, {k: (0, {}) for k in ids},
                {"p": pair}, Metric([25, 54]))
        self.assertEqual(enrich_walks(*args, starting_topics=5)["minimum"], 5)
        pair["extend_repeated"] = True
        args[2].extend([[0, 2, 3], [1, 4, 5]])
        self.assertEqual(enrich_walks(*args, starting_topics=5)["minimum"], 5)
        args[2].pop()
        self.assertEqual(enrich_walks(*args, starting_topics=5)["minimum"], 6)
        self.assertEqual(cards[0]["a"], old)
        self.assertEqual(cards[0]["b"]["compare"], old["place"][1:3])
        self.assertEqual(chosen["b"], "Path")
