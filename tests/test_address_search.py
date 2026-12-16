import unittest

from harness.address_search import compile_rows


class AddressSearchTest(unittest.TestCase):
    config = {"localities": {"v": "Vilnius", "g": "Grigiškės"}}
    point = dict(street="Paupio g.", label="Paupio g. 10", locality="v",
                 lon=25.3220001, lat=54.6849999)
    bounds = [25, 54, 26, 55]

    def test_rounding_bounds_locality_and_repeat(self):
        points = [self.point, dict(self.point, locality="g", lon=25.111),
                  dict(self.point, lon=24), dict(self.point, label="")]
        data = compile_rows(points, self.config, self.bounds)
        self.assertEqual(data, compile_rows(reversed(points), self.config, self.bounds))
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["streets"], [
            ["Paupio g.", "Grigiškės", "10,25111000,54685000"],
            ["Paupio g.", "Vilnius", "10,25322000,54685000"],
        ])

    def test_reject_ambiguous_register_entries(self):
        for point in (self.point, dict(self.point, label="Paupio g. 3;4")):
            with self.assertRaises(ValueError):
                compile_rows([self.point, point], self.config, self.bounds)
