"""FA stage 1a (DS-350): the link generators read tracked inputs only and refuse a missing one."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
sys.path.insert(0, str(ROOT))
import link_inputs  # noqa: E402
import link_net_allocation as lna  # noqa: E402

LINKS = ROOT / 'design/stack/geometry/links'


def tracked(paths):
    out = subprocess.run(['git', 'ls-files', '--', *paths], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return set(out.split())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Inputs(unittest.TestCase):
    def test_every_links_gate_input_is_a_tracked_file(self):
        paths = list(link_inputs.LINKS_GATE_INPUTS)
        self.assertEqual(link_inputs.missing(paths, ROOT), [])
        self.assertEqual(tracked(paths), set(paths))

    def test_allocation_inputs_are_tracked_and_present(self):
        self.assertEqual(lna.missing_inputs(), [])
        own = [lna.GATE, lna.K_NETS, *lna.FRONT.values()]
        self.assertNotIn(lna.K_FILE, own)
        self.assertEqual(tracked(own), set(own))

    def test_allocation_refuses_a_missing_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = lna.missing_inputs(Path(tmp))
        self.assertIn(lna.K_NETS, missing)
        self.assertIn(lna.GATE, missing)
        old = sys.argv
        try:
            sys.argv = ['link_net_allocation.py', '--check']
            real = lna.missing_inputs
            lna.missing_inputs = lambda root=None: [lna.K_NETS]
            with self.assertRaises(SystemExit) as stop:
                lna.main()
            self.assertIn('missing input', str(stop.exception.code))
        finally:
            sys.argv = old
            lna.missing_inputs = real

    def test_k_net_extract_carries_the_pinned_board_hash(self):
        nets, k_sha = lna.k_nets()
        pinned = json.loads((LINKS / 'link-net-allocation.json').read_text())['provenance']['input_sha256'][lna.K_FILE]
        self.assertEqual(k_sha, pinned)
        self.assertGreater(len(nets), 1000)


class Fh12Copies(unittest.TestCase):
    def test_copies_match_their_recorded_hashes(self):
        doc = json.loads((LINKS / 'fh12-inputs.json').read_text())
        self.assertEqual(sorted(doc['files']), ['fh12-allocation-candidate-sub.json', 'fh12-allocation-candidate.json',
                                                'fh12-site-ds269.json', 'fh12-site-run2e.json'])
        for name, row in doc['files'].items():
            self.assertEqual(sha(LINKS / name), row['sha256'], name)
            origin = row['origin'].split(' ')[0]
            if (ROOT / origin).exists():
                self.assertEqual(sha(ROOT / origin), row['sha256'], origin)

    def test_ds269_copy_is_the_ds303_durable_record(self):
        self.assertTrue(sha(LINKS / 'fh12-site-ds269.json').startswith('0c9f5e50'))


if __name__ == '__main__':
    unittest.main()
