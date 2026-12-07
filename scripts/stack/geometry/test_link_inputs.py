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
import link_net_allocation as lna  # noqa: E402

LINKS = ROOT / 'design/stack/geometry/links'


def tracked(paths):
    out = subprocess.run(['git', 'ls-files', '--', *paths], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return set(out.split())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Inputs(unittest.TestCase):
    def test_allocation_inputs_are_tracked_files(self):
        paths = lna.inputs()
        self.assertEqual([p for p in paths if not (ROOT / p).is_file()], [])
        self.assertEqual(tracked(paths), set(paths))
        self.assertFalse(any(p.startswith('.circuit-cache') for p in paths))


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
