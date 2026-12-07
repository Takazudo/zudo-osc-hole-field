"""FA stage 1a: sync.py frees removed board items in C++ (KiCad 10.0.6 BOARD.Remove() wrapper quirk), without KiCad."""
import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
SYNC = ROOT / 'scripts/pcbgen/sync.py'


class FakeBoard:
    def __init__(self): self.calls = []
    def Delete(self, item): self.calls.append(('Delete', item))
    def Remove(self, item): self.calls.append(('Remove', item))


class DiscardTest(unittest.TestCase):
    def load_sync(self):
        with mock.patch.dict(sys.modules, {'pcbnew': types.ModuleType('pcbnew')}):
            sys.modules.pop('scripts.pcbgen.sync', None)
            from scripts.pcbgen import sync
            sys.modules.pop('scripts.pcbgen.sync', None)
            return sync

    def test_discard_deletes_in_cpp(self):
        board, item = FakeBoard(), object()
        self.load_sync().discard(board, item)
        self.assertEqual(board.calls, [('Delete', item)])

    def test_sync_never_calls_remove(self):
        source = SYNC.read_text()
        self.assertIsNone(re.search(r'board\.Remove\(', source))
        self.assertEqual(len(re.findall(r'(?<!def )discard\(board,', source)), 5)


if __name__ == '__main__':
    unittest.main()
