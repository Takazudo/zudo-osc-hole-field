"""DS-384 (4): the registered baseline native step keeps its cause and signature; the verifier rejects any other outcome."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.checks import ci_native_baseline as cnb  # noqa: E402
from scripts.pcbgen.control_geometry_replan import revise  # noqa: E402


class CiNativeBaseline(unittest.TestCase):
    def setUp(self):
        (self.row,) = cnb.rows()

    def test_row_names_the_ci_step(self):
        workflow = (ROOT / '.github/workflows/check.yml').read_text()
        self.assertIn('name: ' + self.row['step'], workflow)
        self.assertIn('run: ' + self.row['command'], workflow)
        self.assertEqual(self.row['signature'], 'ValueError: Original P outline differs from the reviewed conflict')

    def test_canonical_outline_raises_the_registered_signature(self):
        proposal = json.loads((ROOT / 'design/partition/control-ground-feasibility/proposal.json').read_text())
        original = json.loads((ROOT / proposal['canonical_definition']).read_text())
        partition = json.loads((ROOT / proposal['source_partition']).read_text())
        lands = [t for t in partition['load_side_terminals'] if t['board'] == 'P']
        with self.assertRaises(ValueError) as caught:
            revise(original, proposal, lands)
        self.assertEqual(f'{type(caught.exception).__name__}: {caught.exception}', self.row['signature'])

    def test_verdict_accepts_only_the_registered_failure(self):
        trace = 'Traceback (most recent call last):\n  File "x.py"\n' + self.row['signature'] + '\n\n'
        self.assertEqual(cnb.verdict(self.row, 1, trace), self.row['signature'])
        with self.assertRaisesRegex(ValueError, 'passes'):
            cnb.verdict(self.row, 0, trace)
        with self.assertRaisesRegex(ValueError, 'signature changed'):
            cnb.verdict(self.row, 1, 'ValueError: Control layout definition or source receipt drift: .receipt.json\n')
        with self.assertRaisesRegex(ValueError, 'signature changed'):
            cnb.verdict(self.row, 1, trace + 'later output\n')
        with self.assertRaisesRegex(ValueError, 'signature changed'):
            cnb.verdict(self.row, 1, '')


if __name__ == '__main__':
    unittest.main()
