import unittest

from harness.context import ROOT
from harness.fuel_inventory import network
from harness.fuel_stations import compile_stations, forecourt, load_catalog, station_id


class FuelStationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile, cls.inventory = load_catalog(ROOT / 'configs/vilnius-fuel-stations.json')

    def test_inventory_and_neutral_fallback(self):
        stations = self.inventory['stations']
        self.assertEqual(len(set(map(station_id, stations))), len(stations))
        self.assertEqual(sum(self.inventory['networks'].values()), len(stations))
        for site in stations:
            spec = forecourt(site, self.profile, self.inventory['osm_snapshot'])
            self.assertTrue(spec['parts'])
            self.assertGreater(site['width'], 0)
            self.assertGreaterEqual(site['length'], site['width'])
            letters = [p for p in spec['parts'] if p['kind'] == 'fascia-letters']
            if site['network'] in self.profile['networks']:
                self.assertEqual({p['text'] for p in letters}, {site['network'].upper()})
            else:
                self.assertFalse(letters)
        self.assertEqual(network({'name': 'Independent', 'operator': 'Holding Co.'}, {}), 'Independent')

    def test_reuses_mapped_canopy_and_preserves_reserved_host(self):
        row = dict(osm='node/1', host='way/2', origin=[0, 0], placement='mapped-cover', name='Test',
                   address='', network='Unknown', length=16, width=9, yaw=0)
        inventory = dict(self.inventory, stations=[row])
        building = dict(id='building-osm-way-2', properties={'footprint_source': 'https://www.openstreetmap.org/way/2'})
        scene = dict(bbox=[-1,-1,1,1], buildings={'features':[building]}, geography={'features':[]}, metrics={})
        models = []
        compile_stations(scene, self.profile, inventory, models)
        self.assertEqual([m['target'] for m in models], [building['id']])
        self.assertFalse(scene['geography']['features'])
        compile_stations(scene, self.profile, inventory, models)
        self.assertEqual(len(models), 1)
        self.assertEqual(scene['metrics']['fuel_stations']['conflicting_hosts'], ['fuel-node-1'])
