"""DS-361: crossing coverage moves from the GH packing to the flat links. Every crossing net of io-partition.json is
carried by exactly one link from each board it touches (K is the link far end): an EL net by one P link through
the EL-P joint, every other board by one of its own links. Under the SUB allocation the four SUB nets ride P-K as
LOGIC; under the original allocation the retired O2/O4 crossings are the open SUB gap and nothing else."""
import json
import sys
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.partition import flat_links as fl  # noqa: E402

SUB_NETS = {'/O2/SUB_SEL_A', '/O2/SUB_SEL_B', '/O4/SUB_SEL_A', '/O4/SUB_SEL_B'}


def coverage(alloc_path, alloc=None):
    part = fl.read(fl.PARTITION)
    board = {c['ref']: c['board'] for c in part['assignment']['components']}
    io = fl.read('design/reports/io-partition.json')
    alloc = alloc or fl.read(alloc_path)
    carry = defaultdict(list)
    for x in alloc['links']:
        for p in x['positions']:
            if p['kind'] == 'signal':
                carry[(p['net'], x['front_board'])].append((x['id'], p.get('class')))
    via_p = {e['net'] for e in alloc['el_pass_through_via_P']}
    gaps, wrong = [], []
    for r in io['allowed_crossings']:
        if r['kind'] == 'power/return':
            continue
        for b in sorted({board[m['ref']] for m in r['members']} - {'K'}):
            if b == 'EL':
                ok = r['net'] in via_p and len(carry[(r['net'], 'P')]) == 1
            else:
                ok = len(carry[(r['net'], b)]) == 1
            if not ok:
                (gaps if b in fl.RETIRED_BOARDS else wrong).append((r['net'], b))
    return gaps, wrong, carry


class LinkCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alloc = json.loads((ROOT / 'design/partition/link-family.json').read_text())['projection']['allocation']
        cls.gaps, cls.wrong, cls.carry = coverage(cls.alloc)

    def test_every_crossing_of_a_current_board_is_carried_once(self):
        self.assertEqual(self.wrong, [])

    def test_retired_board_crossings(self):
        # DS-387 (2). Old: only the -sub allocation carries the SUB nets. New: the S3 allocation too. Reason: it copies
        # every non-JR link of the -sub allocation, P-K-P-L08 with the four SUB nets among them.
        if self.alloc in (fl.ALLOC_SUB, fl.ALLOC_S3):
            self.assertEqual(self.gaps, [])
            for net in SUB_NETS:
                links = self.carry[(net, 'P')]
                self.assertEqual(len(links), 1, net)
                self.assertTrue(links[0][0].startswith('P-K-'), net)
                self.assertEqual(links[0][1], 'LOGIC', net)
        else:
            # The open SUB gap (flat_links.WAITING_SUB): only O2/O4 crossings, seven each.
            self.assertEqual(sorted({b for _, b in self.gaps}), ['O2', 'O4'])
            self.assertEqual(len(self.gaps), 14)

    def test_a_dropped_or_doubled_net_is_caught(self):
        alloc = fl.read(self.alloc)
        jl = next(x for x in alloc['links'] if x['front_board'] == 'JL')
        pos = next(p for p in jl['positions'] if p['kind'] == 'signal')
        net = pos['net']
        pos['kind'], pos['net'] = 'unused', None
        self.assertIn((net, 'JL'), coverage(self.alloc, alloc)[1])
        pos['kind'], pos['net'] = 'signal', net
        spare = next(p for x in alloc['links'] if x['front_board'] == 'JL' and x is not jl
                     for p in x['positions'] if p['kind'] != 'signal')
        spare['kind'], spare['net'] = 'signal', net
        self.assertIn((net, 'JL'), coverage(self.alloc, alloc)[1])


if __name__ == '__main__':
    unittest.main()
