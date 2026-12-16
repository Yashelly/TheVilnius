import copy
from datetime import datetime, timezone
import unittest

from harness import experience as exp

BBOX = [25.2, 54.65, 25.3, 54.75]
CLOCK = {"date": "2026-12-04", "timeZone": "Europe/Vilnius", "latitude": 54.7, "longitude": 25.255}


def scene(**extra):
    base = {
        "version": 1,
        "bbox": list(BBOX),
        "landmarks": [
            {"id": "outside", "lon": 26.5, "lat": 54.7},
            {"id": "first", "lon": 25.25, "lat": 54.7, "camera": {"eye": [25.25, 54.69], "look_at": [25.25, 54.7]}},
            {"id": "second", "lon": 25.22, "lat": 54.68},
        ],
    }
    base.update(extra)
    return base


def hour_minutes(text):
    h, m = text.split(":")
    return int(h) * 60 + int(m)


class DeriveTests(unittest.TestCase):
    def test_default_home_is_first_landmark_inside_bbox(self):
        block = exp.derive(scene())
        self.assertEqual(block["version"], 1)
        self.assertIn("first", block["home"]["source"])
        self.assertEqual((block["home"]["lon"], block["home"]["lat"]), (25.25, 54.7))
        self.assertEqual(block["home"]["heading_deg"], 0.0)
        self.assertEqual(block["origin"]["home"], "derived")
        self.assertEqual(block["origin"]["bounds"], "derived")
        self.assertEqual(block["bounds"]["bbox"], BBOX)
        self.assertEqual(block["zoom"]["min_distance_m"], 6)
        self.assertEqual(exp.validate(block, scene()), ["no default hour (the scene has no clock); the game keeps the present time"])

    def test_bbox_centre_without_landmarks(self):
        block = exp.derive({"bbox": BBOX})
        self.assertAlmostEqual(block["home"]["lon"], 25.25)
        self.assertAlmostEqual(block["home"]["lat"], 54.7)
        self.assertIn("centre", block["home"]["source"])

    def test_configured_landmark(self):
        block = exp.derive(scene(), {"home": {"landmark": "second"}})
        self.assertEqual((block["home"]["lon"], block["home"]["lat"]), (25.22, 54.68))
        self.assertIn("configured", block["home"]["source"])
        self.assertEqual(block["origin"]["home"], "configured")
        with self.assertRaises(ValueError):
            exp.derive(scene(), {"home": {"landmark": "nope"}})

    def test_configured_coordinates_and_numbers(self):
        block = exp.derive(scene(), {"home": {"lon": 25.21, "lat": 54.66, "distance_m": 700, "heading_deg": 120, "tilt_deg": 40}})
        home = block["home"]
        self.assertEqual((home["lon"], home["lat"]), (25.21, 54.66))
        self.assertEqual((home["distance_m"], home["heading_deg"], home["tilt_deg"]), (700, 120, 40))
        partial = exp.derive(scene(), {"home": {"distance_m": 900}})["home"]
        self.assertEqual(partial["distance_m"], 900)
        self.assertEqual(partial["lon"], 25.25)

    def test_bounds_override(self):
        block = exp.derive(scene(), {"bounds": [25.21, 54.66, 25.29, 54.74]})
        self.assertEqual(block["bounds"]["bbox"], [25.21, 54.66, 25.29, 54.74])
        self.assertEqual(block["bounds"]["source"], "configured")
        self.assertEqual(block["origin"]["bounds"], "configured")

    def test_distance_scales_with_extent_within_limits(self):
        small = exp.derive({"bbox": [25.2, 54.69, 25.201, 54.691]})["home"]["distance_m"]
        large = exp.derive({"bbox": [20.0, 50.0, 30.0, 60.0]})["home"]["distance_m"]
        self.assertEqual(small, 250)
        self.assertEqual(large, 1500)

    def test_default_hour_from_clock(self):
        # Opening hour: the afternoon sun at 70 % of the day's maximum elevation (docs/UX-PLAN.md 4.4).
        winter = exp.derive(scene(clock=CLOCK))
        self.assertTrue(hour_minutes("13:45") <= hour_minutes(winter["default_hour"]) <= hour_minutes("14:30"), winter["default_hour"])
        self.assertEqual(winter["origin"]["default_hour"], "derived")
        self.assertIn("70%", winter["default_hour_source"])
        summer = exp.derive(scene(clock=dict(CLOCK, date="2026-06-21")))
        self.assertTrue(hour_minutes("16:15") <= hour_minutes(summer["default_hour"]) <= hour_minutes("17:15"), summer["default_hour"])
        self.assertEqual(exp.validate(winter, scene(clock=CLOCK)), [])

    def test_opening_sun_is_seventy_percent_of_the_day_maximum(self):
        from zoneinfo import ZoneInfo
        for day in ("2026-03-20", "2026-06-21", "2026-12-04"):
            hour, _ = exp.opening_hour(dict(CLOCK, date=day))
            local = datetime.fromisoformat(f"{day}T{hour}").replace(tzinfo=ZoneInfo(CLOCK["timeZone"]))
            elevation = exp.sun_elevation(local.astimezone(timezone.utc), CLOCK["latitude"], CLOCK["longitude"])
            noon = max(exp.sun_elevation(local.replace(hour=h, minute=m).astimezone(timezone.utc), CLOCK["latitude"], CLOCK["longitude"])
                       for h in range(10, 15) for m in range(0, 60, 5))
            # The 5-minute sample at or before the crossing: at most about one degree above 70 %.
            self.assertTrue(0.7 * noon <= elevation <= 0.7 * noon + 1.2, (day, hour, elevation, noon))

    def test_polar_night_gives_the_highest_point(self):
        hour, note = exp.opening_hour(dict(CLOCK, latitude=78.2, date="2026-12-21"))
        self.assertIn("below the horizon", note)
        self.assertTrue(hour_minutes("10:30") <= hour_minutes(hour) <= hour_minutes("12:30"), hour)

    def test_configured_default_hour_wins(self):
        block = exp.derive(scene(clock=CLOCK), {"default_hour": "08:15"})
        self.assertEqual(block["default_hour"], "08:15")
        self.assertEqual(block["default_hour_source"], "configured")
        self.assertEqual(block["origin"]["default_hour"], "configured")

    def test_incomplete_clock_gives_no_hour(self):
        block = exp.derive(scene(clock={"date": "2026-12-04"}))
        self.assertNotIn("default_hour", block)


DISTRICTS = [
    {"name": "Žvėrynas", "lon": 25.21, "lat": 54.69, "area_km2": 2.6},
    {"name": "Old Ring", "lon": 25.251, "lat": 54.701, "area_km2": 4.0},
    {"name": "Faraway", "lon": 26.9, "lat": 54.7, "area_km2": 30.0},
]


class PlacesTests(unittest.TestCase):
    def test_default_places_are_nearest_landmarks_then_districts_inside_the_bounds(self):
        block = exp.derive(scene(), None, DISTRICTS)
        kinds = [(p["kind"], p["id"]) for p in block["places"]]
        self.assertEqual(kinds[0], ("landmark", "first"))
        self.assertEqual(kinds[1], ("landmark", "second"))
        self.assertEqual([p["name"] for p in block["places"] if p["kind"] == "district"], ["Old Ring", "Žvėrynas"])
        self.assertNotIn("outside", [p["id"] for p in block["places"]])
        self.assertEqual(block["origin"]["places"], "derived")
        self.assertIn("derived", block["places_source"])
        self.assertEqual(exp.validate(block, scene()), ["no default hour (the scene has no clock); the game keeps the present time"])

    def test_district_ids_are_plain_ascii_slugs(self):
        place = exp.district_place(DISTRICTS[0])
        self.assertEqual(place["id"], "district-zverynas")
        self.assertEqual(place["kind"], "district")
        self.assertTrue(700 <= place["distance_m"] <= 3000)

    def test_district_distance_grows_with_area_within_limits(self):
        small = exp.district_place({"name": "A", "lon": 25.2, "lat": 54.7, "area_km2": 0.1})["distance_m"]
        large = exp.district_place({"name": "B", "lon": 25.2, "lat": 54.7, "area_km2": 400})["distance_m"]
        self.assertEqual((small, large), (700, 3000))

    def test_configured_places_keep_their_order_and_names(self):
        block = exp.derive(scene(), {"places": [{"district": "Žvėrynas", "name": "Zverynas"}, {"landmark": "second"},
                                                {"districts": "all"}]}, DISTRICTS)
        self.assertEqual([p["id"] for p in block["places"]], ["district-zverynas", "second", "district-old-ring"])
        self.assertEqual(block["places"][0]["name"], "Zverynas")
        self.assertEqual(block["places"][1]["view"], "second")
        self.assertEqual(block["origin"]["places"], "configured")
        self.assertEqual(block["places_source"], "configured")

    def test_configured_places_are_checked_against_the_scene(self):
        with self.assertRaises(ValueError):
            exp.derive(scene(), {"places": [{"landmark": "outside"}]}, DISTRICTS)
        with self.assertRaises(ValueError):
            exp.derive(scene(), {"places": [{"district": "Nowhere"}]}, DISTRICTS)
        with self.assertRaises(ValueError):
            exp.derive(scene(), {"places": [{"street": "x"}]}, DISTRICTS)

    def test_a_district_waits_for_the_base_layer(self):
        block = exp.derive(scene(), {"places": [{"landmark": "first"}, {"district": "Žvėrynas"}]}, [])
        self.assertEqual([p["id"] for p in block["places"]], ["first"])

    def test_landmark_place_frames_the_curated_camera(self):
        place = exp.landmark_place({"id": "x", "name": "X", "lon": 25.25, "lat": 54.7,
                                    "camera": {"eye": [25.25, 54.699], "look_at": [25.25, 54.7]}})
        self.assertEqual((place["view"], place["kind"], place["tilt_deg"]), ("x", "landmark", 55))
        self.assertAlmostEqual(place["heading_deg"], 0.0, delta=0.1)
        self.assertAlmostEqual(place["distance_m"], 178, delta=1)
        east = exp.landmark_place({"id": "y", "lon": 25.25, "lat": 54.7, "camera": {"eye": [25.249, 54.7], "look_at": [25.25, 54.7]}})
        self.assertAlmostEqual(east["heading_deg"], 90.0, delta=1)
        offset = exp.landmark_place({"id": "z", "lon": 25.2, "lat": 54.7, "camera": {"offset": [215, 80, 440]}})
        self.assertTrue(320 < offset["heading_deg"] < 340, offset)
        self.assertTrue(40 <= offset["tilt_deg"] <= 62 and 120 <= offset["distance_m"] <= 700)
        bare = exp.landmark_place({"id": "w", "lon": 25.2, "lat": 54.7})
        self.assertEqual((bare["distance_m"], bare["heading_deg"], bare["tilt_deg"]), (240, 0.0, 55))

    def test_validate_rejects_broken_places(self):
        good = exp.derive(scene(), None, DISTRICTS)
        for name, mutate in {
            "kind": lambda b: b["places"][0].update(kind="street"),
            "number": lambda b: b["places"][0].update(lon="x"),
            "duplicate": lambda b: b["places"].append(dict(b["places"][0])),
            "not a list": lambda b: b.update(places="x"),
        }.items():
            block = copy.deepcopy(good)
            mutate(block)
            with self.subTest(name), self.assertRaises(ValueError):
                exp.validate(block, scene())

    def test_load_districts_reads_the_base_file(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "scene.json").write_text(json.dumps({"base": {"file": "base.json"}}))
            Path(directory, "base.json").write_text(json.dumps({
                "origin": [25.255, 54.7], "districts": [{"name": "Old Ring", "x": 0, "z": 0, "area_km2": 4.0}, {"x": 1, "z": 1}]}))
            found = exp.load_districts(directory)
            self.assertEqual([d["name"] for d in found], ["Old Ring"])
            self.assertAlmostEqual(found[0]["lon"], 25.255, places=5)
            self.assertAlmostEqual(found[0]["lat"], 54.7, places=5)
            self.assertEqual(exp.load_districts(Path(directory, "missing")), [])


class ValidateTests(unittest.TestCase):
    def setUp(self):
        self.scene = scene(clock=CLOCK)
        self.block = exp.derive(self.scene)

    def mutated(self, **changes):
        block = copy.deepcopy(self.block)
        for path, value in changes.items():
            target = block
            *parents, last = path.split("__")
            for key in parents:
                target = target[key]
            target[last] = value
        return block

    def test_derived_block_is_valid(self):
        self.assertEqual(exp.validate(self.block, self.scene), [])

    def test_rejections(self):
        cases = {
            "home outside bounds": self.mutated(home__lon=26.0),
            "tilt 95": self.mutated(home__tilt_deg=95),
            "heading 360": self.mutated(home__heading_deg=360),
            "bad hour": self.mutated(default_hour="25:00"),
            "bounds elsewhere": self.mutated(bounds={"bbox": [10.0, 50.0, 10.1, 50.1]}),
            "wrong version": self.mutated(version=2),
            "distance outside zoom": self.mutated(zoom={"min_distance_m": 6, "max_distance_m": 100}),
        }
        for name, block in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                exp.validate(block, self.scene)
        with self.assertRaises(ValueError):
            exp.validate("not a block", self.scene)

    def test_home_not_over_any_tile_warns(self):
        far = dict(self.scene, tiles=[{"bbox": [10.0, 50.0, 10.1, 50.1]}])
        warnings = exp.validate(self.block, far)
        self.assertTrue(any("not over any built tile" in w for w in warnings), warnings)
        near = dict(self.scene, tiles=[{"bbox": [25.2, 54.65, 25.3, 54.75]}])
        self.assertEqual(exp.validate(self.block, near), [])

    def test_wide_bounds_warn(self):
        wide_scene = {"bbox": [20.0, 50.0, 30.0, 60.0]}
        warnings = exp.validate(exp.derive(wide_scene), wide_scene)
        self.assertTrue(any("80 km" in w for w in warnings))


class SunTests(unittest.TestCase):
    def test_noon_elevation_in_june(self):
        # Solar noon at 25.255 E is near 10:20 UTC (EEST 13:20).
        best = max(exp.sun_elevation(datetime(2026, 6, 21, 9, 0, tzinfo=timezone.utc).replace(minute=m, hour=h), 54.7, 25.255)
                   for h in (9, 10, 11) for m in range(0, 60, 5))
        self.assertAlmostEqual(best, 58.7, delta=1.0)
        self.assertAlmostEqual(exp.sun_elevation(datetime(2026, 6, 21, 10, 20, tzinfo=timezone.utc), 54.7, 25.255), 58.7, delta=1.0)

    def test_night_is_below_horizon(self):
        self.assertLess(exp.sun_elevation(datetime(2026, 12, 4, 22, 0, tzinfo=timezone.utc), 54.7, 25.255), 0)


if __name__ == "__main__":
    unittest.main()
