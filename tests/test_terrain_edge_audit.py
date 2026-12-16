import unittest
from unittest.mock import patch

from harness import terrain_edge_audit


class TerrainEdgeAuditTest(unittest.TestCase):
    def test_cli_fails_when_gap_exceeds_allowed_offset(self):
        with patch.object(terrain_edge_audit, 'audit', return_value={'after_max_m': 0.041}), \
             patch('sys.argv', ['terrain_edge_audit', 'unused']), patch('builtins.print'):
            with self.assertRaises(SystemExit) as result:
                terrain_edge_audit.main()
        self.assertEqual(result.exception.code, 1)

    def test_cli_accepts_the_intentional_offset(self):
        with patch.object(terrain_edge_audit, 'audit', return_value={'after_max_m': 0.03}), \
             patch('sys.argv', ['terrain_edge_audit', 'unused']), patch('builtins.print'):
            terrain_edge_audit.main()
