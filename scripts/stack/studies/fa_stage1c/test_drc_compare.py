#!/usr/bin/env python3
"""Review of e1b21029 item B: drc_compare.py refuses the vacuous and the unasserted FA4 verdicts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drc_compare as dc  # noqa: E402


def report(violations=(), parity=0, unconnected=0):
    return {'violations': [{'type': t, 'items': [{'description': d} for d in items]} for t, items in violations],
            'schematic_parity': [{'type': 'missing_footprint'}] * parity,
            'unconnected_items': [{}] * unconnected}


NETLIST = '''(export
\t(nets
\t\t(net
\t\t\t(code "1")
\t\t\t(node (ref "R1"))
\t\t\t(node (ref "R2"))
\t\t\t(node (ref "R3"))
\t\t)
\t\t(net
\t\t\t(code "2")
\t\t\t(node (ref "R4"))
\t\t)
\t)
)
'''


class DrcCompare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, doc):
        p = self.d / name
        p.write_text(json.dumps(doc) if not isinstance(doc, str) else doc)
        return str(p)

    PAIR = ('clearance', ['Pad 1 [N] of R1 on F.Cu', 'Track [N2] on F.Cu'])

    def test_pairs_pass(self):
        a = self.put('a.json', report([self.PAIR, ('silk_overlap', ['x', 'y'])]))
        b = self.put('b.json', report([self.PAIR, ('silk_overlap', ['x', 'y'])]))
        self.assertTrue(dc.pairs(a, b)['FA4'])

    def test_pairs_refuse_an_empty_target(self):
        a = self.put('a.json', report())
        b = self.put('b.json', report())
        out = dc.pairs(a, b)
        self.assertTrue(out['pairs_equal'])
        self.assertFalse(out['FA4'])

    def test_pairs_require_parity_zero(self):
        a = self.put('a.json', report([self.PAIR], parity=1))
        b = self.put('b.json', report([self.PAIR]))
        self.assertFalse(dc.pairs(a, b)['FA4'])

    def test_pairs_compare_non_copper_types(self):
        a = self.put('a.json', report([self.PAIR, ('silk_overlap', ['x', 'y'])]))
        b = self.put('b.json', report([self.PAIR]))
        self.assertFalse(dc.pairs(a, b)['FA4'])

    def test_pairs_compare_courtyard_items(self):
        a = self.put('a.json', report([self.PAIR, ('courtyards_overlap', ['Footprint R1', 'Footprint R2'])]))
        b = self.put('b.json', report([self.PAIR, ('courtyards_overlap', ['Footprint R1', 'Footprint R3'])]))
        self.assertFalse(dc.pairs(a, b)['FA4'])

    def test_netlist_connections(self):
        self.assertEqual(dc.netlist_connections(self.put('n.net', NETLIST)), 2)

    def test_no_copper_asserts_the_unconnected_count(self):
        a = self.put('a.json', report([('clearance', ['p', 'q'])], unconnected=2))
        b = self.put('b.json', report())
        net = self.put('n.net', NETLIST)
        self.assertTrue(dc.no_copper(a, b, net, self.put('u.json', {'run.kicad_pcb': {'unconnected': 2}}),
                                     'run.kicad_pcb')['FA4'])
        self.assertFalse(dc.no_copper(a, b, net, self.put('v.json', {'run.kicad_pcb': {'unconnected': 3}}),
                                      'run.kicad_pcb')['FA4'])


if __name__ == '__main__':
    unittest.main()
