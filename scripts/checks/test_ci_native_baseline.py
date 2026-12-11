"""DS-384 (4), DS-386 (T11): registered baseline native steps keep their cause and signature; the verifier rejects any other outcome."""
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
        (self.row,) = [r for r in cnb.rows() if r['step'] == 'Rebuild and check the control layout and partial copper']

    def test_row_names_the_ci_step(self):
        workflow = (ROOT / '.github/workflows/check.yml').read_text()
        self.assertIn('name: ' + self.row['step'], workflow)
        self.assertIn('run: ' + self.row['command'], workflow)
        self.assertEqual(self.row['signature'], 'ValueError: Original P outline differs from the reviewed conflict')

    def test_every_row_names_its_ci_step_and_command(self):
        workflow = (ROOT / '.github/workflows/check.yml').read_text()
        steps = {}
        for block in workflow.split('- name: ')[1:]:
            steps[block.splitlines()[0].strip()] = block
        rows = cnb.rows()
        self.assertEqual(len({(r['step'], r['command']) for r in rows}), len(rows))
        for row in rows:
            self.assertIn(row['step'], steps)
            self.assertIn(row['command'], steps[row['step']])
            self.assertEqual(row['outcome'], 'fail')

    def test_t11_rows_pin_their_signatures(self):
        t11 = {r['command']: r['signature'] for r in cnb.rows() if r['decision'] == 'DS-386 (T11)'}
        self.assertEqual(t11, {
            'bash scripts/kicad/run.sh python3 scripts/pcbgen/check_octave.py --disposable': 'ValueError: native DRC incomplete',
            'bash scripts/kicad/run.sh python3 scripts/pcbgen/fixtures/check_octave_mutations.py': 'ValueError: native DRC incomplete',
            'bash scripts/kicad/run.sh python3 scripts/pcbgen/check_stage_optical.py --disposable':
                'ValueError: native DRC gate failed: 181 errors, 22 unconnected, 0 parity',
        })
        for row in cnb.rows():
            if row['decision'] == 'DS-386 (T11)':
                self.assertTrue(row['closes'].startswith('T11 (DS-386)'))
                with self.assertRaisesRegex(ValueError, 'passes'):
                    cnb.verdict(row, 0, row['signature'])
                with self.assertRaisesRegex(ValueError, 'signature changed'):
                    cnb.verdict(row, 1, 'ValueError: undeclared custom rules or root library table\n')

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
