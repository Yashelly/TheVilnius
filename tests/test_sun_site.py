import unittest
from types import SimpleNamespace

from harness.context import ROOT
from harness.street_lighting import sun_site


class SunSiteTest(unittest.TestCase):
    def test_city_origin_feeds_the_scene_clock(self):
        context = SimpleNamespace(reference=lambda name: ROOT / "configs" / name)
        site = sun_site(context, "vilnius")
        self.assertEqual((site["latitude"], site["longitude"]), (54.7, 25.255))
        self.assertEqual(sun_site(context, "no-such-city"), {})


if __name__ == "__main__":
    unittest.main()
