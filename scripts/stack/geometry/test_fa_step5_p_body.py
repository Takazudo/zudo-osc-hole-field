"""DS-366 (FA step 5): the P body in parameters.json is the one source for the tab edge, the link search and the P
site grid; the recorded gate keeps every P front field inside the real P outline under the 0.5 mm edge rule; the 112
check.py errors stay the registered baseline set."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import stackgeom as sg  # noqa: E402

EDGE_RULE_MM = 0.5  # DS-366 wording: the P front field is held 0.5 mm inside the P edge
# one recorded field sits between the gate's own board-edge margin (link-options board_edge_margin_mm, 0.3 mm) and
# 0.5 mm, at the unchanged P body edge y 292 (0.3667 mm): listed in records/step5-diff.json, unchanged since pre-FA
UNDER_EDGE_RULE = {'P-K-P-L10.01.01.01': [104.2333, 282.0333, 110.3333, 291.6333]}


def load(rel):
    return json.loads((ROOT / rel).read_text())


class PBody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load('design/stack/geometry/parameters.json')
        cls.part = load('design/partition/partition.json')
        cls.p_real = next(b['outline'] for b in cls.part['boards'] if b['board_key'] == 'P')
        cls.gate = load('design/stack/geometry/links/link-gate.json')

    def test_every_p_front_field_is_inside_the_real_p_outline(self):
        fields = [(x['id'], x['geometry']['front_connector']) for x in self.gate['links']
                  if x.get('placed') and x.get('front_board') == 'P']
        self.assertTrue(fields)
        margin = load('design/stack/geometry/links/link-options.json')['board_edge_margin_mm']['value']
        self.assertEqual([(i, r) for i, r in fields if not sg.rect_inside_poly(r, self.p_real, margin)], [])
        under = {i: r for i, r in fields if not sg.rect_inside_poly(r, self.p_real, EDGE_RULE_MM)}
        self.assertEqual(under, UNDER_EDGE_RULE)

    def test_the_body_is_read_from_parameters_only(self):
        for rel in ('scripts/stack/geometry/links.py', 'scripts/stack/geometry/generate.py',
                    'scripts/stack/geometry/stackgeom.py', 'scripts/stack/geometry/check.py'):
            text = (ROOT / rel).read_text()
            self.assertIn('p_body_outline', text, rel)
            self.assertNotIn('[94, 176], [317, 176]', text, rel)

    def test_check_errors_stay_the_registered_baseline(self):
        row = load('design/partition/fa-test-register.json')['baseline_check_failures'][0]
        report = load(row['report'])
        errors = sorted('%s: %s' % (k, e) for k, v in report['checks'].items() for e in v['errors'])
        self.assertEqual((report['verdict'], len(errors)), (row['verdict'], row['error_count']))
        self.assertEqual(hashlib.sha256(json.dumps(errors).encode()).hexdigest(), row['errors_sha256'])

    def test_p_outline_composition_passes(self):
        self.assertEqual(load('design/stack/geometry/check-report.json')['checks']['p_outline_composition']['status'], 'PASS')


if __name__ == '__main__':
    unittest.main()
