"""DS-346 tie classes and position terms T1 to T4 in links_gate.allocation_errors, on synthetic links."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import links_gate as lg  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]


def link(*items):
    """'G' ground, 'U' unused, or (net, class[, extra fields])."""
    out = []
    for i, x in enumerate(items, 1):
        if x == 'G':
            out.append({'pos': i, 'kind': 'ground'})
        elif x == 'U':
            out.append({'pos': i, 'kind': 'unused'})
        else:
            p = {'pos': i, 'kind': 'signal', 'net': x[0], 'class': x[1], 'site': 's'}
            p.update(x[2] if len(x) > 2 else {})
            out.append(p)
    return out


def terms(errs, tag):
    return [e for e in errs if e.startswith(tag + ':')]


class TieTerms(unittest.TestCase):
    def test_no_tie_class_leaves_errors_unchanged(self):
        ps = link('G', ('A', 'ANALOGUE'), 'G', ('B', 'PRECISION'), 'G')
        self.assertEqual(lg.allocation_errors(ps), [])
        self.assertEqual(lg.tie_term_errors(ps), [])

    def test_t1_tie_input_neighbourhood_and_outer(self):
        ok = link('G', 'G', ('I1', 'TIE_INPUT'), 'U', ('I2', 'TIE_INPUT'), 'G', 'G')
        self.assertEqual(terms(lg.allocation_errors(ok), 'T1'), [])
        near = link('G', 'G', ('I1', 'TIE_INPUT'), 'G', ('A', 'ANALOGUE'), 'G', 'G')
        self.assertEqual(len(terms(lg.allocation_errors(near), 'T1')), 1)
        outer = link(('I1', 'TIE_INPUT'), 'G', 'G', 'G')
        self.assertTrue(any('outer position 1' in e for e in terms(lg.allocation_errors(outer), 'T1')))

    def test_t2_led_pair_adjacent_with_clear_outer_sides(self):
        led = {'led': 'D1'}
        ok = link('G', 'U', ('LA', 'LED', led), ('LK', 'LED', led), 'U', 'G')
        errs = lg.allocation_errors(ok)
        self.assertEqual(terms(errs, 'T2'), [])
        self.assertFalse(any('without a ground' in e for e in errs), errs)
        apart = link('G', ('LA', 'LED', led), 'G', ('LK', 'LED', led), 'G', 'G')
        self.assertTrue(terms(lg.allocation_errors(apart), 'T2'))
        crowded = link('G', ('X', 'LOGIC'), ('LA', 'LED', led), ('LK', 'LED', led), 'G', 'G')
        self.assertTrue(any('outer side' in e for e in terms(lg.allocation_errors(crowded), 'T2')))
        unnamed = link('G', ('LA', 'LED'), 'G')
        self.assertTrue(any('names no LED' in e for e in terms(lg.allocation_errors(unnamed), 'T2')))
        clip = {'led': 'D9'}
        pair = link('G', 'G', ('CN', 'CLIP', clip), ('CA', 'CLIP', clip), 'G', 'G')
        self.assertEqual(terms(lg.allocation_errors(pair), 'T2'), [])

    def test_t3_led_kept_from_inputs_precision_and_analogue(self):
        led = {'led': 'D1'}
        for other in ('TIE_INPUT', 'PRECISION', 'ANALOGUE'):
            ps = link('G', (other[:2], other), ('LA', 'LED', led), ('LK', 'LED', led), 'G', 'G')
            self.assertTrue(terms(lg.allocation_errors(ps), 'T3'), other)
        ps = link('G', ('W', 'WIPER'), 'G', ('LA', 'LED', led), ('LK', 'LED', led), 'G', 'G')
        self.assertEqual(terms(lg.allocation_errors(ps), 'T3'), [])

    def test_t4_outputs_outer_and_gate_beside_input(self):
        outer = link(('O', 'TIE_OUTPUT'), 'G', 'G')
        self.assertTrue(terms(lg.allocation_errors(outer), 'T4'))
        gate = link('G', 'G', ('I', 'TIE_INPUT'), ('O', 'TIE_OUTPUT', {'gate': True}), 'G', 'G')
        self.assertTrue(terms(lg.allocation_errors(gate), 'T4'))
        plain = link('G', 'G', ('I', 'TIE_INPUT'), 'G', ('O', 'TIE_OUTPUT'), 'G')
        self.assertEqual(terms(lg.allocation_errors(plain), 'T4'), [])


class TieClassRules(unittest.TestCase):
    def test_tie_classes_follow_crossing_kind_and_match_no_current_kind(self):
        le = json.loads((ROOT / 'design/stack/link-electrical/inputs.json').read_text())
        rules = lg.class_rule_list({'class_rules': le['classes'], 'tie_classes': le['tie_classes']})
        self.assertFalse(any(r.get('kind', '').startswith('panel_tie') for r in le['classes']['rules']),
                         'tie rules belong in tie_classes; classes stays the attempt a3 rule list')
        want = {'panel_tie_input': 'TIE_INPUT', 'panel_tie_output': 'TIE_OUTPUT',
                'panel_tie_clip_pair': 'CLIP', 'panel_tie_led_pair': 'LED'}
        for kind, cls in want.items():
            self.assertEqual(lg.classify('/X/NET', {'/X/NET': {kind}}, rules), cls)
        partition = json.loads((ROOT / 'design/partition/connector-packing-candidate.json').read_text())
        kinds = {s['kind'] for h in partition['harnesses'] for s in h['signals']}
        self.assertFalse(kinds & set(want), 'a current harness signal already carries a panel-tie kind')


if __name__ == '__main__':
    unittest.main()
