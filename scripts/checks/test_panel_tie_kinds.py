"""DS-346 panel-tie crossing kinds in io_partition60.crossing_kind, on synthetic nets.

Each kind is admitted only when listed in the relocation file and when every member belongs to a marked instance;
otherwise the existing rule stands, so a `_TIP` net stays forbidden.
"""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.checks import io_partition60 as io

TIES = {'kinds': frozenset(io.PANEL_TIE_KINDS), 'instances': frozenset({'M4A'})}


def m(ref, role, pin, region, uid='', type_='passive'):
    return {'ref': ref, 'unit': 1, 'pin': pin, 'region': region, 'island': '', 'role': role, 'type': type_, 'uid': uid}


def regions_of(nets):
    return {x['ref']: x['region'] for rows in nets.values() for x in rows}


def kind(name, nets, mpn, ties=TIES, instance='M4A'):
    members = nets[name]
    inst = {x['ref']: instance for rows in nets.values() for x in rows}
    return io.crossing_kind(name, members, set(), nets, regions_of(nets), mpn, ties=ties, instance_of=inst)


INPUT = {'/M4A/1_TIP': [m('J1', 'mix4_vca:J_1', 'T', 'jack', 'J:M4A.1'), m('U1', 'input_fault_switch:U', '1', 'core')]}
OUTPUT = {'/M4A/SUM_TIP': [m('J2', 'mix4_vca:J_SUM', 'T', 'jack', 'J:M4A.SUM'), m('R1', 'general_output:R_ISO_B', '2', 'core')]}
CLIP = {'/M4A/C_CLIP_N': [m('D9', 'clip_detector:LED', '1', 'jack', 'L:M4A.CLIP'),
                          m('U2', 'clip_detector:UN', '1', 'core', type_='open_collector'),
                          m('U2', 'clip_detector:UP', '1', 'core', type_='open_collector')],
        '/M4A/C_LED_A': [m('D9', 'clip_detector:LED', '2', 'jack', 'L:M4A.CLIP'), m('R2', 'clip_detector:R_LED', '2', 'core')]}
MPN = {'U1': 'TMUX7412FRRPR', 'R1': 'RC1210FR-07499RL', 'U2': 'LM393BIDR', 'R2': '', 'J1': 'WQP518MA', 'J2': 'WQP518MA',
       'D9': 'APG1005SEC/E-T'}


def bridge(amp_mpn='OPA4197IPWR'):
    """One magnitude indicator: LED D1 on JR, bridge D11-D14, R_SENSE R3 and op-amp unit U3 on K."""
    nets = {
        '/M4A/I_LED_A': [m('D1', 'magnitude_indicator:LED', '2', 'jack', 'L:M4A.LVL'),
                         m('D11', 'magnitude_indicator:D1', '1', 'core'), m('D12', 'magnitude_indicator:D2', '1', 'core')],
        '/M4A/I_LED_K': [m('D1', 'magnitude_indicator:LED', '1', 'jack', 'L:M4A.LVL'),
                         m('D13', 'magnitude_indicator:D3', '2', 'core'), m('D14', 'magnitude_indicator:D4', '2', 'core')],
        '/M4A/I_DRIVE': [m('D11', 'magnitude_indicator:D1', '2', 'core'), m('D13', 'magnitude_indicator:D3', '1', 'core'),
                         m('U3', 'magnitude_indicator:A', '1', 'core', type_='output'), m('R3', 'magnitude_indicator:R_SENSE', '1', 'core')],
        '/M4A/I_SENSE': [m('D12', 'magnitude_indicator:D2', '2', 'core'), m('D14', 'magnitude_indicator:D4', '1', 'core'),
                         m('U3', 'magnitude_indicator:A', '2', 'core', type_='input'), m('R3', 'magnitude_indicator:R_SENSE', '2', 'core')],
    }
    return nets, {'U3': amp_mpn, 'D1': 'APHHS1005QWF/D'}


class PanelTieKinds(unittest.TestCase):
    def test_input_output_clip_and_led_kinds(self):
        self.assertEqual(kind('/M4A/1_TIP', INPUT, MPN), ('panel_tie_input', None))
        self.assertEqual(kind('/M4A/SUM_TIP', OUTPUT, MPN), ('panel_tie_output', None))
        self.assertEqual(kind('/M4A/C_CLIP_N', CLIP, MPN), ('panel_tie_clip_pair', None))
        self.assertEqual(kind('/M4A/C_LED_A', CLIP, MPN), ('panel_tie_clip_pair', None))
        nets, mpn = bridge()
        self.assertEqual(kind('/M4A/I_LED_A', nets, mpn), ('panel_tie_led_pair', None))
        self.assertEqual(kind('/M4A/I_LED_K', nets, mpn), ('panel_tie_led_pair', None))

    def test_nothing_admitted_without_listed_kind_or_marked_instance(self):
        none = {'kinds': frozenset(), 'instances': frozenset({'M4A'})}
        self.assertEqual(kind('/M4A/1_TIP', INPUT, MPN, ties=none), (None, 'raw/exposed jack TIP'))
        self.assertEqual(kind('/M4A/1_TIP', INPUT, MPN, instance='E5'), (None, 'raw/exposed jack TIP'))
        self.assertEqual(io.crossing_kind('/M4A/1_TIP', INPUT['/M4A/1_TIP'], set(), INPUT, regions_of(INPUT), MPN),
                         (None, 'raw/exposed jack TIP'))
        way_a = {'kinds': frozenset(io.PANEL_TIE_KINDS) - {'panel_tie_led_pair'}, 'instances': frozenset({'M4A'})}
        nets, mpn = bridge()
        self.assertIsNone(kind('/M4A/I_LED_A', nets, mpn, ties=way_a)[0])

    def test_other_tip_nets_stay_forbidden(self):
        wrong_pin = {'/M4A/1_TIP': [INPUT['/M4A/1_TIP'][0], m('U1', 'input_fault_switch:U', '16', 'core')]}
        self.assertEqual(kind('/M4A/1_TIP', wrong_pin, MPN), (None, 'raw/exposed jack TIP'))
        extra = {'/M4A/1_TIP': INPUT['/M4A/1_TIP'] + [m('R9', 'high_impedance_input:R', '1', 'core')]}
        self.assertEqual(kind('/M4A/1_TIP', extra, {**MPN, 'R9': ''}), (None, 'raw/exposed jack TIP'))
        front = {'/M4A/1_TIP': [INPUT['/M4A/1_TIP'][0], m('U1', 'input_fault_switch:U', '1', 'jack')]}
        self.assertEqual(kind('/M4A/1_TIP', front, MPN)[0], None)
        other_r = {'/M4A/SUM_TIP': [OUTPUT['/M4A/SUM_TIP'][0], m('R1', 'general_output:R_ISO_A', '2', 'core')]}
        self.assertEqual(kind('/M4A/SUM_TIP', other_r, MPN), (None, 'raw/exposed jack TIP'))
        self.assertEqual(kind('/M4A/SUM_TIP', OUTPUT, {**MPN, 'R1': 'RC0603FR-07499RL'}), (None, 'raw/exposed jack TIP'))

    def test_clip_needs_both_nets_and_led_needs_the_whole_bridge_on_k(self):
        half = {'/M4A/C_CLIP_N': CLIP['/M4A/C_CLIP_N'],
                '/M4A/C_LED_A': [CLIP['/M4A/C_LED_A'][0], m('R2', 'clip_detector:R_LED', '2', 'jack')]}
        self.assertIsNone(kind('/M4A/C_CLIP_N', half, MPN)[0])
        self.assertIsNone(kind('/M4A/C_CLIP_N', CLIP, {**MPN, 'U2': 'LM393DR'})[0])
        nets, mpn = bridge()
        nets['/M4A/I_SENSE'][-1] = m('R3', 'magnitude_indicator:R_SENSE', '2', 'jack')
        nets['/M4A/I_DRIVE'][-1] = m('R3', 'magnitude_indicator:R_SENSE', '1', 'jack')
        self.assertIsNone(kind('/M4A/I_LED_A', nets, mpn)[0])


class RelocationFlags(unittest.TestCase):
    def test_current_relocation_file_admits_exactly_the_ruled_ties(self):
        """DS-387 (4). Old: the current relocation file admits nothing (kinds and instances empty). New: it admits
        exactly the ruled ties of the S3 move, input 22, output 15, clip pair 4 and LED pair 34 nets (way B: the 4
        panel_tie_led_pair nets plus the 30 one-span indicator bridges the S3 blocks bring to K). Reason: Addendum 11
        T2 (DS-381) lists the four kinds and marks the S3 blocks of M4A, M4B, E5, E6, E3 and W1."""
        ties = io.panel_ties()
        self.assertEqual(ties['kinds'], frozenset(io.PANEL_TIE_KINDS))
        self.assertEqual(ties['instances'], frozenset({'M4A', 'M4B', 'E5', 'E6', 'E3', 'W1'}))
        report = json.loads((io.ROOT / 'design/reports/io-partition.json').read_text())
        reloc = json.loads((io.ROOT / 'design/partition/k-block-relocation.json').read_text())
        s3 = {r for b in reloc['blocks'] if b.get('panel_tie') for r in b['members']}
        counts = {k: 0 for k in ('input', 'output', 'clip', 'led')}
        for row in report['allowed_crossings']:
            kind_ = row['kind']
            if kind_ == 'panel_tie_input':
                counts['input'] += 1
            elif kind_ == 'panel_tie_output':
                counts['output'] += 1
            elif kind_ == 'panel_tie_clip_pair':
                counts['clip'] += 1
            elif kind_ == 'panel_tie_led_pair' or (kind_ == io.INDICATOR_BRIDGE_KIND
                                                   and any(x['ref'] in s3 for x in row['members'])):
                counts['led'] += 1
        self.assertEqual(counts, {'input': 22, 'output': 15, 'clip': 4, 'led': 34})
        self.assertEqual(report['forbidden_crossings'], [])

    def test_current_relocation_file_admits_no_unmarked_instance(self):
        """Negative case kept: an instance outside the S3 blocks stays forbidden under the current flags."""
        ties = io.panel_ties()
        self.assertEqual(kind('/M4A/1_TIP', INPUT, MPN, ties=ties), ('panel_tie_input', None))
        for other in ('E4', 'O4', 'M4C'):
            self.assertEqual(kind('/M4A/1_TIP', INPUT, MPN, ties=ties, instance=other), (None, 'raw/exposed jack TIP'))

    def test_flags_are_read_and_checked(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'r.json'
            path.write_text(json.dumps({'panel_tie_kinds': ['panel_tie_input'],
                                        'blocks': [{'instance': 'M4A', 'panel_tie': True}, {'instance': 'O4'}]}))
            self.assertEqual(io.panel_ties(path), {'kinds': frozenset({'panel_tie_input'}), 'instances': frozenset({'M4A'})})
            path.write_text(json.dumps({'panel_tie_kinds': ['tie_anything'], 'blocks': []}))
            with self.assertRaises(ValueError):
                io.panel_ties(path)
            path.write_text(json.dumps({'blocks': [{'instance': 'M4A', 'panel_tie': 'yes'}]}))
            with self.assertRaises(ValueError):
                io.panel_ties(path)


class ReviewFindings(unittest.TestCase):
    """Code review of step 5a: findings 6 and 7."""

    def test_ties_load_lazily_in_build(self):
        import inspect
        self.assertFalse(hasattr(io, 'PANEL_TIES'), 'panel ties must not be read at import time')
        self.assertIn('ties', inspect.signature(io.build).parameters)

    def test_relocation_file_without_blocks_reads_as_no_ties(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'r.json'
            path.write_text(json.dumps({'panel_tie_kinds': []}))
            self.assertEqual(io.panel_ties(path), {'kinds': frozenset(), 'instances': frozenset()})

    def test_an_existing_indicator_bridge_keeps_its_kind(self):
        nets, mpn = bridge(amp_mpn=io.INDICATOR_BRIDGE_MPN)
        self.assertEqual(kind('/M4A/I_LED_A', nets, mpn), (io.INDICATOR_BRIDGE_KIND, None))
        self.assertEqual(kind('/M4A/I_LED_K', nets, mpn), (io.INDICATOR_BRIDGE_KIND, None))


class RelocatedRoute(unittest.TestCase):
    """DS-351 item 4: a bridge moved to K by assignment classifies as when the source rows already say core."""

    def test_relocated_bridge_classifies_as_in_the_emulated_case(self):
        emulated, mpn = bridge()
        relocated, _ = bridge()
        for rows in relocated.values():
            for x in rows:
                if x['region'] == 'core':
                    x['region'] = 'jack'  # source rows still on the front board; only the assignment moves them
        regions = regions_of(emulated)
        inst = {x['ref']: 'M4A' for rows in relocated.values() for x in rows}
        for name in ('/M4A/I_LED_A', '/M4A/I_LED_K'):
            members = [{**x, 'region': regions[x['ref']]} for x in relocated[name]]
            got = io.crossing_kind(name, members, set(), relocated, regions, mpn, ties=TIES, instance_of=inst)
            self.assertEqual(got, kind(name, emulated, mpn))
            self.assertEqual(got, ('panel_tie_led_pair', None))


if __name__ == '__main__':
    unittest.main()
