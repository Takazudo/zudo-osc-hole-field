import json
import sys
import unittest
from pathlib import Path
from unittest import mock

import heights

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pinned_inputs  # noqa: E402

# DS-398 (2). Old: run() read the live link gate and osc-core sheets. New: it reads them at the blobs the
# retained result was recorded on (da84de2e; gate SHA-256 as result.json gate_sha256). Reason: later link-gate
# and K-sheet steps (T7 scope) rewrote those inputs; the study result stays historical and is not rewritten.
RECORDED_AT = 'da84de2ed46bd23f3e60401617d36399e5751986'
GATE = 'design/stack/geometry/links/link-gate.json'
GATE_BLOB = ('fa1116ab377aad9bfffd04cc7d8252ae6f252495',
             '1c091c1d6d4b9c000f770a0e604cb986d5c55e44cb77ea22083249afbf5cdb0d')
SHEETS = 'boards/osc-core/sheets'


class Heights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        files = {GATE: GATE_BLOB, **{p: (b, None) for p, b in pinned_inputs.tree_blobs(RECORDED_AT, SHEETS).items()}}
        with pinned_inputs.pinned_tree(files, exact=[SHEETS]) as root, \
                mock.patch.object(heights, 'ROOT', root), mock.patch.object(heights, 'GATE', root / GATE):
            cls.out = heights.run()

    def test_matches_retained_result(self):
        self.assertEqual(self.out, json.loads((HERE / 'result.json').read_text()))

    def test_every_case_accounted(self):
        self.assertEqual(sum(self.out['tally'].values()), 31)

    def test_lower_cases_have_all_neighbours_sourced_below_body(self):
        lim = self.out['closed_height_min_mm']
        for c in self.out['cases']:
            if c['verdict'].startswith('LOWER'):
                if c['verdict'].endswith('(sourced)'):
                    self.assertFalse(c['open_items'])
                self.assertTrue(all(n['max_mm'] is not None and n['max_mm'] < lim for n in c['neighbours']))

    def test_missing_height_stays_not_shown(self):
        ev = json.loads((HERE / 'evidence.json').read_text())
        for c in self.out['cases']:
            if any(ev['heights'].get(n['mpn']) is None for n in c['neighbours']):
                self.assertEqual(c['verdict'], 'NOT SHOWN')

    def test_changed_source_fails(self):
        ev = json.loads((HERE / 'evidence.json').read_text())
        ev['heights']['BAT54S,215']['sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            heights.verify_sources(ev)


if __name__ == '__main__':
    unittest.main()
