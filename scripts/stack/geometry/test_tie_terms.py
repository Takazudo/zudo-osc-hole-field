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


class T5AndPreference(unittest.TestCase):
    """Addendum 11 T2 (DS-352, DS-357): T5 and the extended DS-78 preference."""

    def test_t5_clip_needs_three_clear_positions_to_other_signals(self):
        clip = {'led': 'D9'}
        ok = link('G', ('A', 'ANALOGUE'), 'G', 'U', 'G', ('CN', 'CLIP', clip), ('CA', 'CLIP', clip), 'G', 'U', 'G', ('B', 'ANALOGUE'), 'G')
        self.assertEqual(terms(lg.allocation_errors(ok), 'T5'), [])
        near = link('G', ('A', 'ANALOGUE'), 'G', 'U', ('CN', 'CLIP', clip), ('CA', 'CLIP', clip), 'G', 'U', 'G', 'G')
        self.assertEqual(len(terms(lg.allocation_errors(near), 'T5')), 2)  # one per CLIP net
        beside_led = link('G', 'U', ('LA', 'LED', {'led': 'D1'}), ('LK', 'LED', {'led': 'D1'}), 'U',
                          ('CN', 'CLIP', clip), ('CA', 'CLIP', clip), 'G', 'G')
        self.assertEqual(terms(lg.allocation_errors(beside_led), 'T5'), [])

    def test_extended_preference_is_listed_not_an_error_on_tie_links(self):
        led = {'led': 'D1'}
        # DS-357. Old: on every a8 link a DS-78 outer-position miss is an allocation error. New: on a link with a tie
        # class the extended preference applies and a miss is listed by preference_misses, not an error. Reason:
        # Addendum 10 "A miss is listed, not an error". A link without a tie class keeps the DS-78 error (below).
        miss = link('G', ('P', 'PRECISION'), 'G', ('LA', 'LED', led), ('LK', 'LED', led), 'G', ('A', 'ANALOGUE'), 'G')
        self.assertFalse(any('DS-78' in e for e in lg.allocation_errors(miss)))
        self.assertEqual(len(lg.preference_misses(miss)), 1)
        met = link('G', ('LA', 'LED', led), ('LK', 'LED', led), 'G', ('P', 'PRECISION'), 'G', ('W', 'WIPER'), 'G')
        self.assertEqual(lg.preference_misses(met), [])
        plain = link('G', ('P', 'PRECISION'), 'G', ('A', 'ANALOGUE'), 'G', ('W', 'WIPER'), 'G')
        self.assertTrue(any('DS-78' in e for e in lg.allocation_errors(plain)))
        self.assertEqual(lg.preference_misses(plain), [])


class ReviewFindings(unittest.TestCase):
    """Code review of step 5a: findings 2 and 8."""

    def allocate(self, signals, n=40):
        out = lg.allocation(signals, n)
        self.assertEqual(lg.allocation_errors(out), [], out)
        return out

    def test_allocation_places_tie_classes_without_rule_errors(self):
        led, clip = {'led': 'D1'}, {'led': 'D9'}
        cases = [
            [('I1', 'TIE_INPUT', 's'), ('I2', 'TIE_INPUT', 's')],
            [('O1', 'TIE_OUTPUT', 's', {'gate': True}), ('I1', 'TIE_INPUT', 's')],
            [('LA', 'LED', 's', led), ('LK', 'LED', 's', led), ('CN', 'CLIP', 's', clip), ('CA', 'CLIP', 's', clip)],
            [('A', 'ANALOGUE', 's'), ('P', 'PRECISION', 's'), ('W', 'WIPER', 's'), ('O1', 'TIE_OUTPUT', 's'),
             ('LA', 'LED', 's', led), ('LK', 'LED', 's', led), ('I1', 'TIE_INPUT', 's'), ('I2', 'TIE_INPUT', 's')],
            [('L1', 'LOGIC', 's'), ('L2', 'LOGIC', 's'), ('I1', 'TIE_INPUT', 's'), ('A', 'ANALOGUE', 's')],
        ]
        for signals in cases:
            out = self.allocate(signals)
            placed = {p['net']: p for p in out if p['kind'] == 'signal'}
            self.assertEqual(set(placed), {s[0] for s in signals})
            for s in signals:
                for k, v in (s[3] if len(s) > 3 else {}).items():
                    self.assertEqual(placed[s[0]][k], v)

    def test_tie_classes_have_an_outer_rank_and_a_circuit_count(self):
        for c in lg.TIE_CLASSES:
            self.assertIn(c, lg.OUTER_RANK)
        classes = ['TIE_INPUT', 'TIE_INPUT', 'ANALOGUE']
        need = lg.circuits_needed(classes)
        self.assertEqual(need, len(lg.allocation([(str(i), c, 's') for i, c in enumerate(classes)], 40)
                                   ) - sum(1 for p in lg.allocation([(str(i), c, 's') for i, c in enumerate(classes)], 40)
                                           if p['kind'] == 'unused'))

    def test_too_short_link_still_refuses(self):
        with self.assertRaises(ValueError):
            lg.allocation([('I1', 'TIE_INPUT', 's'), ('A', 'ANALOGUE', 's')], 4)

    def test_t3_runs_when_the_led_name_is_missing(self):
        ps = link('G', ('A', 'ANALOGUE'), ('LA', 'LED'), 'G', 'G')
        errs = lg.allocation_errors(ps)
        self.assertTrue(terms(errs, 'T2'))
        self.assertTrue(terms(errs, 'T3'), errs)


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
        # DS-348 way B (Addendum 11 T2): one-span indicator LED nets of the S3 instances are LED; F1 on JL-K keeps ANALOGUE
        self.assertEqual(lg.classify('/M4A/C1_LED_A', {'/M4A/C1_LED_A': {'indicator_led_bridge_one_span'}}, rules), 'LED')
        self.assertEqual(lg.classify('/F1/C1_LED_A', {'/F1/C1_LED_A': {'indicator_led_bridge_one_span'}}, rules), 'ANALOGUE')
        self.assertIn('T5', le['tie_classes']['terms'])
        partition = json.loads((ROOT / 'design/partition/connector-packing-candidate.json').read_text())
        kinds = {s['kind'] for h in partition['harnesses'] for s in h['signals']}
        self.assertFalse(kinds & set(want), 'a current harness signal already carries a panel-tie kind')


class ReviewFixes(unittest.TestCase):
    """Review of the merged 5a code (2026-12-07): LED pairing, the counting path and LED identity."""

    def test_count_and_allocation_agree_when_no_led_is_named(self):
        classes = ['ANALOGUE', 'LED', 'LED', 'CLIP', 'CLIP', 'TIE_OUTPUT']
        sig = [(str(i), c, 's') for i, c in enumerate(classes)]
        need = lg.circuits_needed(classes)
        out = lg.allocation(sig, need)
        self.assertEqual(sum(1 for p in out if p['kind'] != 'unused'), need)

    def test_count_and_allocation_agree_with_named_leds_and_t2_holds(self):
        classes = ['ANALOGUE', 'LED', 'LED', 'CLIP', 'CLIP', 'TIE_OUTPUT']
        leds = [None, 'D1', 'D1', 'D2', 'D2', None]
        sig = [(str(i), c, 's', lg.led_field(c, l)) for i, (c, l) in enumerate(zip(classes, leds))]
        need = lg.circuits_needed(classes, leds=leds)
        out = lg.allocation(sig, need)
        self.assertEqual(sum(1 for p in out if p['kind'] != 'unused'), need)
        self.assertEqual([e for e in lg.allocation_errors(out) if e.startswith('T2')], [])
        self.assertLess(need, lg.circuits_needed(classes))

    def test_link_record_carries_the_led_of_each_line(self):
        class Ctx:
            rule, adapter_order = 'a8', None
        site = {'signals': ['A', 'LA', 'LK'], 'classes': ['ANALOGUE', 'LED', 'LED'], 'leds': [None, 'D7', 'D7']}
        size = {'id': 's40', 'circuits': 40, 'connector': 'c', 'cable': 'k', 'cable_length_mm': 50}
        rec = lg.link_record(Ctx(), 'T-L01', 'JR-K', 'JR', ['S1'], {'S1': site}, size)
        self.assertEqual(rec['circuits_needed'], sum(1 for p in rec['positions'] if p['kind'] != 'unused'))
        self.assertEqual({p.get('led') for p in rec['positions'] if p.get('class') == 'LED'}, {'D7'})
        self.assertEqual(lg.allocation_errors(rec['positions']), [])

    def test_counting_does_not_build_a_padded_allocation(self):
        orig = lg.allocation
        lg.allocation = lambda *a, **k: (_ for _ in ()).throw(AssertionError('allocation called'))
        try:
            self.assertGreater(lg.circuits_needed(['TIE_INPUT', 'ANALOGUE', 'LED', 'LED']), 0)
        finally:
            lg.allocation = orig

    def test_led_identity_names_one_led_per_net(self):
        spec = {'/X/LA': [{'ref': 'D1', 'role': 'magnitude_indicator:LED'}, {'ref': 'R1', 'role': 'x:R'}],
                '/X/LB': [{'ref': 'D1', 'role': 'a:LED'}, {'ref': 'D2', 'role': 'b:LED'}], '/X/N': []}
        self.assertEqual(lg.led_identity(['/X/LA', '/X/LB', '/X/N'], spec), {'/X/LA': 'D1'})


class SecondReviewFixes(unittest.TestCase):
    """Second review of a8de0d59..d54a825b: the LED pairing on the rider, c6 and check paths, and its provenance."""

    def host(self):
        pos = [{'pos': 1, 'kind': 'ground'},
               {'pos': 2, 'kind': 'signal', 'net': 'LA', 'class': 'LED', 'site': 'S1', 'led': 'D7'},
               {'pos': 3, 'kind': 'signal', 'net': 'LK', 'class': 'LED', 'site': 'S1', 'led': 'D7'}]
        pos += [{'pos': i, 'kind': 'ground' if i == 4 else 'unused'} for i in range(4, 21)]
        return {'id': 'H1', 'circuits': 20, 'positions': pos}

    def test_rider_reallocation_keeps_the_led_pair(self):
        import links_gate_part2 as p2

        class Ctx:
            rule, adapter_order = 'a8', None
        host = self.host()
        sigs = p2.link_signals(host) + [('R', 'TIE_OUTPUT', 'S2')]
        p2.reallocate(Ctx(), host, sigs, {('S2', 'R'): 'L9'})
        self.assertEqual(host['circuits_needed'], sum(1 for p in host['positions'] if p['kind'] != 'unused'))
        self.assertEqual({p.get('led') for p in host['positions'] if p.get('class') == 'LED'}, {'D7'})
        self.assertEqual([e for e in lg.allocation_errors(host['positions']) if e.startswith('T2')], [])

    def test_c6_count_pairs_the_named_leds(self):
        import links_gate_c6 as c6
        sig = [{'kind': 'signal', 'net': 'A', 'class': 'ANALOGUE', 'site': 's'},
               {'kind': 'signal', 'net': 'LA', 'class': 'LED', 'site': 's', 'led': 'D1'},
               {'kind': 'signal', 'net': 'LK', 'class': 'LED', 'site': 's', 'led': 'D1'}]
        link = {'id': 'C1', 'circuits': 12}
        try:
            c6._pack(link, [sig[0], None, None, sig[1], sig[2], None])
        except ValueError:
            pass  # the c6 order rules may refuse this synthetic order after the count is written
        self.assertEqual(link['c6_circuits_needed'],
                         lg.circuits_needed(['ANALOGUE', 'LED', 'LED'], leds=[None, 'D1', 'D1']))

    def test_led_identity_refuses_another_root(self):
        with self.assertRaises(ValueError):
            lg.led_identity(['/X/LA'], root='/nonexistent-tree')

    def test_gate_sites_pins_the_led_identity_it_read(self):
        seen = {}

        def fake_identity(names, spec_nets=None, root=None):
            seen['root'] = root
            return {n: 'D1' for n in names}
        inp = {'root': ROOT, 'partition': {'harnesses': [{'signals': [
                   {'net': '/X/LA', 'kind': 'panel_tie_led_pair'}, {'net': '/X/LK', 'kind': 'panel_tie_led_pair'}]}]},
               'tie_classes': {'rules': [{'class': 'LED', 'kind': 'panel_tie_led_pair'}]},
               'class_rules': {'rules': [{'class': 'ANALOGUE', 'kind': '*'}]},
               'cand': {}, 'gopts': {'adapters': {'class_of_signals': {'a8': 'STATIC'}}},
               'fixing_list': {'fixings': [], 'access_holes': []}, 'compliance': {'inputs_sha256': '', 'nodes': []}}
        saved = (lg.links.link_sites, lg.adapter_sites, lg.led_identity)
        lg.links.link_sites = lambda cand: [{'id': 'S1', 'signals': ['/X/LA', '/X/LK']}]
        lg.adapter_sites = lambda cand: {}
        lg.led_identity = fake_identity
        try:
            sites = lg.gate_sites(inp)
        finally:
            lg.links.link_sites, lg.adapter_sites, lg.led_identity = saved
        self.assertEqual(sites[0]['leds'], ['D1', 'D1'])
        self.assertEqual(seen['root'], ROOT)
        hashes = lg.input_hashes(inp)
        self.assertEqual(hashes[lg.LED_IDENTITY_KEY], lg.pinned_object({'/X/LA': 'D1', '/X/LK': 'D1'}))
        inp.pop('led_identity')
        self.assertNotIn(lg.LED_IDENTITY_KEY, lg.input_hashes(inp))

    def test_check_flags_a_recorded_led_that_differs(self):
        pos = [{'pos': 1, 'kind': 'signal', 'net': 'LA', 'class': 'LED', 'site': 's', 'led': 'D9'},
               {'pos': 2, 'kind': 'signal', 'net': 'LK', 'class': 'LED', 'site': 's', 'led': 'D1'},
               {'pos': 3, 'kind': 'signal', 'net': 'A', 'class': 'ANALOGUE', 'site': 's'}]
        errs = lg.led_field_errors('L1', pos, {'LA': 'D1', 'LK': 'D1'})
        self.assertEqual(len(errs), 1)
        self.assertIn('LA records LED D9', errs[0])


if __name__ == '__main__':
    unittest.main()
