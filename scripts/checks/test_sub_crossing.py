"""DS-358 (1) and DS-363: the io_partition60 crossing kind 'SUB toggle contact to pull-up', its count in the cut, and
the UNRESOLVED SUB resistors carried with a blank identity."""
import json
import unittest
from pathlib import Path

from scripts.checks.io_partition60 import crossing_kind

ROOT = Path(__file__).resolve().parents[2]
KIND = 'SUB toggle contact to pull-up'


def member(ref, pin, role, uid=''):
    return {'ref': ref, 'pin': pin, 'role': role, 'type': 'passive', 'uid': uid}


def case(common='AGND', pull_rail='+5V', foreign=False):
    members = [member('SW201', '3', 'oscillator:SUB_TOGGLE', 'C:O2.OCT'),
               member('RB1235', '2', 'oscillator:R_SUB_A_PULL'), member('RB1236', '1', 'oscillator:R_SUB_A_SER')]
    if foreign:
        members.append(member('RB1240', '1', 'oscillator:R_SUB_TH_TOP'))
    nets = {'/O2/SUB_SEL_A': members, common: [member('SW201', '2', 'oscillator:SUB_TOGGLE')],
            pull_rail: [member('RB1235', '1', 'oscillator:R_SUB_A_PULL')]}
    regions = {'SW201': 'control', 'RB1235': 'core', 'RB1236': 'core', 'RB1240': 'core'}
    return members, nets, regions


class SubCrossing(unittest.TestCase):
    def kind(self, **kw):
        members, nets, regions = case(**kw)
        return crossing_kind('/O2/SUB_SEL_A', members, set(), nets, regions)

    def test_the_declared_crossing_is_admitted(self):
        self.assertEqual(self.kind(), (KIND, None))

    def test_a_foreign_member_is_refused(self):
        self.assertNotEqual(self.kind(foreign=True)[0], KIND)

    def test_a_common_off_agnd_is_refused(self):
        self.assertNotEqual(self.kind(common='+5V')[0], KIND)

    def test_a_pull_up_off_plus_5v_is_refused(self):
        self.assertNotEqual(self.kind(pull_rail='+12V')[0], KIND)

    def test_the_cut_holds_exactly_the_four_sub_nets(self):
        io = json.loads((ROOT / 'design/reports/io-partition.json').read_text())
        nets = sorted(r['net'] for r in io['allowed_crossings'] if r['kind'] == KIND)
        self.assertEqual(nets, ['/O2/SUB_SEL_A', '/O2/SUB_SEL_B', '/O4/SUB_SEL_A', '/O4/SUB_SEL_B'])
        for r in io['allowed_crossings']:
            if r['kind'] == KIND:
                self.assertEqual({m['ref'][:2] for m in r['direction']['source_nodes']}, {'RB'})


class UnresolvedSubResistors(unittest.TestCase):
    """DS-354, DS-363: R_SAW_PULL, R_SUB_TH_HYS and R_SUB_ISO stay UNRESOLVED. They keep the RT0603BRD07100KL symbol
    name (listed in records/steps-2-3-5-6-stop.json) but carry no MPN and no LCSC number."""

    def test_blank_identity(self):
        io = json.loads((ROOT / 'design/reports/io-partition.json').read_text())
        rows = [p for p in io['physical_packages'] if p['instance'] in ('O2', 'O4')
                and p['ref'][2:].endswith(('39', '42', '43')) and p['ref'].startswith('RB') and len(p['ref']) == 6]
        self.assertEqual(sorted(p['ref'] for p in rows), ['RB1239', 'RB1242', 'RB1243', 'RB1439', 'RB1442', 'RB1443'])
        for p in rows:
            self.assertEqual((p['mpn'], p['symbol']), ('', 'RT0603BRD07100KL'), p['ref'])
        sheets = [(ROOT / f'schematic/sheets/oscillator_tssop_{s}.kicad_sch').read_text() for s in ('o2', 'o4')]
        from design.spec.instrument import specification
        families, _ = specification()
        roles = {'oscillator:R_SAW_PULL', 'oscillator:R_SUB_TH_HYS', 'oscillator:R_SUB_ISO'}
        parts = [p for f in families if f.name in ('oscillator_tssop_o2', 'oscillator_tssop_o4') for p in f.parts
                 if p.attributes.get('Role') in roles]
        self.assertEqual(len(parts), 6)
        for p in parts:
            self.assertEqual((p.attributes.get('MPN'), p.attributes.get('LCSC')), ('', ''))
        self.assertTrue(all(sheets))


if __name__ == '__main__':
    unittest.main()
