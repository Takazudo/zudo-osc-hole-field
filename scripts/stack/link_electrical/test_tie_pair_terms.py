"""DS-351 pair terms for the panel-tie classes in link_ratios (brief Addendum 8 item 3), on synthetic links."""
import copy
import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_electrical as le  # noqa: E402
import link_ratios as lr  # noqa: E402

TERMS = Path(__file__).resolve().parents[1] / 'studies/s3_gate4/tie-terms-ds351.json'
BASE = {'ANALOGUE>ANALOGUE': {'min_V': 1e-3}}


def inputs():
    inp = le.load_inputs()
    t = json.loads(TERMS.read_text())
    out = copy.deepcopy(inp)
    out['aggressors'].update(t['aggressors'])
    out['victims'].update(t['victims'])
    return out


def link(*cells):
    """cells: 'G', or (net, class) or (net, class, led); an 8-circuit C81339 link at 40 mm."""
    pos = []
    for i, c in enumerate(cells, 1):
        if c == 'G':
            pos.append({'pos': i, 'kind': 'ground'})
        else:
            pos.append({'pos': i, 'kind': 'signal', 'net': c[0], 'class': c[1], 'site': 's', **({'led': c[2]} if len(c) > 2 else {})})
    return {'id': 'T', 'joint': 'JR-K', 'front_board': 'JR', 'circuits': len(pos), 'cable': 'C81339', 'cable_length_mm': 40.0,
            'positions': pos}


class TiePairTerms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inp = inputs()

    def test_tracked_inputs_refuse_a_tie_class_without_terms(self):
        # Addendum 11 T2 item 3 (DS-387). Old: the tracked inputs.json (no tie terms) raised. New: inputs without the
        # tie aggressor terms raise, and the tracked inputs.json, which now carries the DS-351 terms, does not.
        # Reason: T2 adds the tie terms to inputs.json; the refusal is the same check on a copy without them.
        bare = copy.deepcopy(le.load_inputs())
        for cls in ('TIE_INPUT', 'TIE_OUTPUT', 'LED', 'CLIP'):
            bare['aggressors'].pop(cls, None)
        cells = link(('a', 'LED', 'D1'), 'G', ('b', 'ANALOGUE'), 'G', 'G', 'G', 'G', 'G')
        with self.assertRaisesRegex(ValueError, 'no aggressor terms for tie class'):
            lr.link_pairs(bare, cells, BASE)
        lr.link_pairs(le.load_inputs(), cells, BASE)

    def test_led_and_clip_are_aggressors_only_and_one_led_is_not_a_pair(self):
        rows, _ = lr.link_pairs(self.inp, link('G', ('a', 'LED', 'D1'), ('k', 'LED', 'D1'), 'G', ('c', 'CLIP', 'D2'),
                                               ('n', 'CLIP', 'D2'), 'G', 'G'), BASE)
        self.assertEqual(rows, [])

    def test_tie_victim_is_measured_against_its_limit(self):
        rows, _ = lr.link_pairs(self.inp, link('G', ('a', 'TIE_OUTPUT'), 'G', ('i', 'TIE_INPUT'), 'G', 'G', 'G', 'G'), BASE)
        r = {x['pair']: x for x in rows}
        self.assertEqual(set(r), {'TIE_OUTPUT>TIE_INPUT', 'TIE_INPUT>TIE_OUTPUT'})
        self.assertEqual(r['TIE_OUTPUT>TIE_INPUT']['limit_V'], 0.01)
        self.assertAlmostEqual(r['TIE_OUTPUT>TIE_INPUT']['ratio'], r['TIE_OUTPUT>TIE_INPUT']['bound_V'] / 0.01)
        self.assertNotIn('harness_min_V', r['TIE_OUTPUT>TIE_INPUT'])

    def test_lower_input_impedance_lowers_the_coupled_level(self):
        x = copy.deepcopy(self.inp)
        lk = link('G', ('a', 'LED', 'D1'), 'G', ('i', 'TIE_INPUT'), 'G', 'G', 'G', 'G')
        r = x['victims']['TIE_INPUT']['source_ohm']
        x['victims']['TIE_INPUT']['nominal_index'] = r.index(max(r))
        hi = lr.link_pairs(x, lk, BASE)[0][0]['bound_V']
        x['victims']['TIE_INPUT']['nominal_index'] = r.index(min(r))
        lo = lr.link_pairs(x, lk, BASE)[0][0]['bound_V']
        self.assertLess(lo, hi)

    def test_tie_aggressor_on_an_existing_victim_uses_the_harness_analogue_reference(self):
        """Review finding 1: scored as an ANALOGUE aggressor would be, with the limit ratio beside it."""
        rows, _ = lr.link_pairs(self.inp, link('G', ('a', 'LED', 'D1'), 'G', ('v', 'ANALOGUE'), 'G', 'G', 'G', 'G'), BASE)
        led = [x for x in rows if x['pair'] == 'LED>ANALOGUE'][0]
        self.assertEqual(led['harness_min_V'], 1e-3)
        self.assertNotIn('limit_V', led)
        self.assertAlmostEqual(led['ratio'], led['bound_V'] / 1e-3)
        self.assertAlmostEqual(led['ratio_vs_limit'], led['bound_V'] / self.inp['victims']['ANALOGUE']['limit_V'])
        self.assertEqual(led['reference'], 'harness ANALOGUE>ANALOGUE')

    def test_clip_on_an_existing_victim_and_any_tie_victim_use_the_limit(self):
        rows, _ = lr.link_pairs(self.inp, link('G', ('c', 'CLIP', 'D2'), 'G', ('v', 'ANALOGUE'), 'G', ('i', 'TIE_INPUT'),
                                               'G', 'G'), BASE)
        want = ('CLIP>ANALOGUE', 'ANALOGUE>TIE_INPUT', 'CLIP>TIE_INPUT')
        self.assertTrue(set(want) <= {r['pair'] for r in rows}, sorted({r['pair'] for r in rows}))
        for r in rows:
            if r['pair'] in want:
                self.assertIn('limit_V', r, r['pair'])
                self.assertAlmostEqual(r['ratio'], r['bound_V'] / r['limit_V'])

    def test_an_led_aggressor_with_analogue_terms_equals_an_analogue_aggressor(self):
        x = copy.deepcopy(self.inp)
        x['aggressors']['LED'] = copy.deepcopy(x['aggressors']['ANALOGUE'])
        a = lr.link_pairs(x, link('G', ('a', 'LED', 'D1'), 'G', ('v', 'ANALOGUE'), 'G', 'G', 'G', 'G'), BASE)[0]
        b = lr.link_pairs(x, link('G', ('a', 'ANALOGUE'), 'G', ('v', 'ANALOGUE'), 'G', 'G', 'G', 'G'), BASE)[0]
        la = [r for r in a if r['aggressor'] == 'a'][0]['bound_V']
        lb = [r for r in b if r['aggressor'] == 'a'][0]['bound_V']
        self.assertAlmostEqual(la, lb, places=15)

    def test_clip_edge_term(self):
        a = self.inp['aggressors']['CLIP']
        par = {'Cm_F': 1e-12, 'Cv_total_F': 1e-11, 'M_eff_H': 1e-9}
        out = le.victim_peak(par, 'CLIP', 'ANALOGUE', self.inp)
        tr, va = a['edge_s'][a['nominal_index']], a['swing_V']
        r = self.inp['victims']['ANALOGUE']['source_ohm'][self.inp['victims']['ANALOGUE']['nominal_index']]
        tau = r * (1e-11 + self.inp['victims']['ANALOGUE']['input_F'])
        v_c = va * r * 1e-12 / tr * (1 - math.exp(-tr / tau))
        v_l = 1e-9 * 2 * (va / a['load_ohm'] + a['load_F'] * va / tr) / tr
        self.assertAlmostEqual(out['edge_V'], v_c + v_l, places=15)
        self.assertNotIn('sine_V', out)

    def test_existing_classes_keep_their_harness_reference(self):
        rows, _ = lr.link_pairs(self.inp, link('G', ('a', 'ANALOGUE'), 'G', ('v', 'ANALOGUE'), 'G', 'G', 'G', 'G'), BASE)
        self.assertTrue(all('harness_min_V' in r and 'limit_V' not in r for r in rows))
        self.assertAlmostEqual(rows[0]['ratio'], rows[0]['bound_V'] / 1e-3)


if __name__ == '__main__':
    unittest.main()
