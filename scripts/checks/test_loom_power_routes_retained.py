"""DS-398 (4), DS-393: the 18 load power routes of the retained loom stay checked against the live partition source.

test_partition35_loom is retired as a historical replay (its setUp stops in the GH packer). Under fh12_flat_link the
loom is retained unchanged apart from partition_source_digest (DS-363); this live test rechecks its power routes."""
import copy
import json
import unittest

from scripts.checks.connector_packing35 import flat_link_family
from scripts.checks.partition35_loom import OUT, ROOT, dumps, power_route_errors, retained


class RetainedLoadPowerRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads((ROOT / 'design/partition/partition-input.json').read_text())
        cls.loom = retained()

    def test_retained_mode_and_committed_form(self):
        self.assertTrue(flat_link_family())
        self.assertEqual(OUT.read_text(), dumps(self.loom) + '\n')

    def test_eighteen_routes_match_the_source_inventory_and_budgets(self):
        power = self.source['load_distribution']
        expected = {'POWER-' + b + '-' + label for b in power['branches'] for label in power['wire_labels']}
        routes = self.loom['load_power_routes']
        self.assertEqual(len(routes), 18)
        self.assertEqual({r['id'] for r in routes}, expected)
        self.assertEqual(power_route_errors(routes, self.source), [])

    def test_changed_route_or_source_is_rejected(self):
        routes = self.loom['load_power_routes']
        self.assertIn('power route inventory differs from source', power_route_errors(routes[:-1], self.source))
        moved = copy.deepcopy(routes)
        moved[0]['points_mm_positive_rear'][0][0] += 1
        self.assertTrue(any('geometry differs' in e for e in power_route_errors(moved, self.source)))
        source = copy.deepcopy(self.source)
        source['load_distribution']['max_wire_length_mm'] = 100
        self.assertTrue(any('exceeds loss budget' in e for e in power_route_errors(routes, source)))


if __name__ == '__main__':
    unittest.main()
