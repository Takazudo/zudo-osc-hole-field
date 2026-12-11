"""DS-377 (3): the sync command runs to a fixed point or refuses, and never drops copper. No KiCad needed.

The KiCad half (EL and O1 from the tracked boards and from the pre-sync commit) is
scripts/pcbgen/test_sync_idempotence.sh.
"""
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def load_sync():
    with mock.patch.dict(sys.modules, {'pcbnew': types.ModuleType('pcbnew')}):
        sys.modules.pop('scripts.pcbgen.sync', None)
        from scripts.pcbgen import sync
        sys.modules.pop('scripts.pcbgen.sync', None)
        return sync


class Item:
    def __init__(self, cls='', name=''):
        self.cls, self.name = cls, name

    def GetClass(self):
        return self.cls

    def GetZoneName(self):
        return self.name


class Board:
    def __init__(self, tracks, zones):
        self.tracks, self.zones = tracks, zones

    def GetTracks(self):
        return self.tracks

    def Zones(self):
        return self.zones


class FixedPointTest(unittest.TestCase):
    def setUp(self):
        self.sync = load_sync()
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'b.kicad_pcb'

    def tearDown(self):
        self.dir.cleanup()

    def passes(self, outputs):
        seq = iter(outputs)
        calls = []

        def run():
            calls.append(1)
            self.path.write_bytes(next(seq))
        return run, calls

    def test_settled_board_takes_one_pass(self):
        self.path.write_bytes(b'A')
        run, calls = self.passes([b'A'])
        self.assertEqual(self.sync.fixed_point([], self.path, run=run), 0)
        self.assertEqual((self.path.read_bytes(), len(calls)), (b'A', 1))

    def test_board_settles_on_the_second_change(self):
        self.path.write_bytes(b'A')
        run, calls = self.passes([b'B', b'C', b'C'])
        self.assertEqual(self.sync.fixed_point([], self.path, run=run), 0)
        self.assertEqual((self.path.read_bytes(), len(calls)), (b'C', 3))

    def test_unsettled_board_is_restored_and_refused(self):
        self.path.write_bytes(b'A')
        run, calls = self.passes([b'B', b'C', b'D'])
        self.assertEqual(self.sync.fixed_point([], self.path, run=run), self.sync.FIXED_POINT_REFUSED)
        self.assertNotEqual(self.sync.FIXED_POINT_REFUSED, 0)
        self.assertEqual((self.path.read_bytes(), len(calls)), (b'A', 3))

    def test_failed_pass_restores_the_original(self):
        self.path.write_bytes(b'A')

        def run():
            self.path.write_bytes(b'half')
            raise subprocess.CalledProcessError(1, 'sync')
        self.assertEqual(self.sync.fixed_point([], self.path, run=run), 1)
        self.assertEqual(self.path.read_bytes(), b'A')

    def test_copper_census_counts_what_sync_must_keep(self):
        board = Board([Item('PCB_TRACK'), Item('PCB_TRACK'), Item('PCB_ARC'), Item('PCB_VIA')],
                      [Item(name='GND fill'), Item(name='pcbgen:osc-octave-1:keepout:X:F.Cu')])
        self.assertEqual(self.sync.copper_census(board, 'osc-octave-1'),
                         {'tracks': 2, 'arcs': 1, 'vias': 1, 'unowned_zones': 1})

    def test_sync_refuses_before_saving_when_copper_drops(self):
        source = (ROOT / 'scripts/pcbgen/sync.py').read_text()
        guard = source.index("sync would drop copper")
        self.assertLess(source.index('copper_before=copper_census(board,board_id)'), guard)
        self.assertLess(guard, source.index('pcbnew.SaveBoard(str(path),board)'))


if __name__ == '__main__':
    unittest.main()
