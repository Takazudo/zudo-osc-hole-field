#!/usr/bin/env python3
"""Review of e1b21029 item C: compare.py fails when a run board has no target."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare  # noqa: E402


class MissingTarget(unittest.TestCase):
    def test_a_run_board_without_a_target_fails(self):
        with tempfile.TemporaryDirectory() as d:
            run, tgt = Path(d) / 'run.json', Path(d) / 'tgt.json'
            run.write_text(json.dumps({'/a/osc-core.kicad_pcb': {}}))
            tgt.write_text(json.dumps({}))
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(compare.main([str(run), str(tgt)]), 2)
            self.assertIn('osc-core.kicad_pcb', err.getvalue())

    def test_a_target_board_without_a_run_board_fails(self):
        with tempfile.TemporaryDirectory() as d:
            run, tgt = Path(d) / 'run.json', Path(d) / 'tgt.json'
            run.write_text(json.dumps({}))
            tgt.write_text(json.dumps({'/t/osc-core.kicad_pcb': {}}))
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(compare.main([str(run), str(tgt)]), 2)
            self.assertIn('target boards without a run board: osc-core.kicad_pcb', err.getvalue())


if __name__ == '__main__':
    unittest.main()
