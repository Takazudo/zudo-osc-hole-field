"""DS-366 step 6 rule (FA step 6): the link search runs on the pre-cut-out K body in parameters.json; every placed
link is legal on the real boards.K outline (with the DS-256 cut-out and the moved K-SUP-1); boards.K equals the body
less the cut-out."""
import copy
import json
import sys
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import links_gate as lg  # noqa: E402


def load(rel):
    return json.loads((ROOT / rel).read_text())


class KBody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load('design/stack/geometry/parameters.json')
        cls.part = load('design/partition/partition.json')
        cls.k = next(b for b in cls.part['boards'] if b['board_key'] == 'K')
        cls.gate = load('design/stack/geometry/links/link-gate.json')
        cls.ctx = types.SimpleNamespace(model=types.SimpleNamespace(margin=0.3), web=2.0)

    def legality(self, links):
        return lg.k_outline_legality(self.ctx, links, self.k['outline'], self.params['k_body_outline']['cutout_rect'],
                                     [(xy, lg.K_SUPPORT_COLLAR_MM) for xy in self.k['supports_mm']], lg.K_NOTCH_LINKS)

    def test_boards_k_is_the_body_less_the_cut_out(self):
        self.assertEqual(self.params['k_body_outline']['cutout_rect'], [4, 8, 98, 118.5])
        self.assertEqual(self.k['supports_mm'][0], [15.5, 121])
        self.assertEqual(lg.k_body_composition(self.params, self.k['outline']), [])
        self.assertTrue(lg.k_body_composition(self.params, self.params['k_body_outline']['outline']))

    def test_the_recorded_gate_is_legal_on_the_real_k_outline(self):
        rec = self.gate['k_outline_legality']
        self.assertEqual(rec, self.legality(self.gate['links']))
        self.assertEqual(rec['links_checked'], sum(1 for x in self.gate['links'] if x.get('placed') and not x.get('gone')))
        self.assertEqual([n['link'] for n in rec['notch_exceptions']], ['JL-K-JL-L05'])

    def _moved(self, lid, dx, dy):
        links = copy.deepcopy(self.gate['links'])
        r = next(x for x in links if x['id'] == lid)
        for k in ('slot', 'K_connector', 'K_tail'):
            q = r['geometry'][k]
            r['geometry'][k] = [q[0] + dx, q[1] + dy, q[2] + dx, q[3] + dy]
        return links

    def test_a_k_rect_in_the_cut_out_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'JL-K-JL-L04'):
            self.legality(self._moved('JL-K-JL-L04', 0, -30))

    def test_a_slot_at_the_cut_out_edge_needs_the_listed_notch(self):
        links = self._moved('JL-K-JL-L05', 0, 0)
        with self.assertRaisesRegex(ValueError, 'JL-K-JL-L05: slot'):
            lg.k_outline_legality(self.ctx, links, self.k['outline'], self.params['k_body_outline']['cutout_rect'],
                                  [], ())

    def test_the_moved_support_collar_is_screened(self):
        links = copy.deepcopy(self.gate['links'])
        r = next(x for x in links if x['id'] == 'JL-K-JL-L04')
        r['geometry']['K_tail'] = [14.0, 119.6, 17.0, 122.0]
        with self.assertRaisesRegex(ValueError, 'support collar at \\(15.5, 121\\)'):
            self.legality(links)

    def test_the_link_model_searches_the_k_body(self):
        src = (HERE / 'links.py').read_text()
        self.assertIn("self.outline['K'] = params['k_body_outline']['outline']", src)
        self.assertIn('self.real_outline = dict(self.outline)', src)


if __name__ == '__main__':
    unittest.main()
