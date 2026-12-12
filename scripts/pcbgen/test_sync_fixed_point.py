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


class V:
    def __init__(self, x, y):
        self.x, self.y = x, y


class Uuid:
    def __init__(self, s):
        self.s = s

    def AsString(self):
        return self.s


class Outline:
    def __init__(self, pts):
        self.pts = pts

    def TotalVertices(self):
        return len(self.pts)

    def CVertex(self, i):
        return V(*self.pts[i])


class LayerSet:
    def Seq(self):
        return [0]


class Item:
    def __init__(self, cls='', name='', uid='u', xy=(0, 0)):
        self.cls, self.name, self.m_Uuid, self.xy = cls, name, Uuid(uid), xy

    def GetClass(self):
        return self.cls

    def GetZoneName(self):
        return self.name

    def GetStart(self):
        return V(*self.xy)

    def GetEnd(self):
        return V(self.xy[0] + 1, self.xy[1])

    def GetMid(self):
        return V(self.xy[0], self.xy[1] + 1)

    GetPosition = GetStart

    def GetWidth(self):
        return 200

    def GetLayer(self):
        return 0

    def GetDrillValue(self):
        return 300

    def TopLayer(self):
        return 0

    def BottomLayer(self):
        return 2

    def Outline(self):
        return Outline([self.xy, (5, 5)])

    def GetLayerSet(self):
        return LayerSet()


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
        counts, ids = self.sync.copper_census(board, 'osc-octave-1')
        self.assertEqual(counts, {'tracks': 2, 'arcs': 1, 'vias': 1, 'unowned_zones': 1})
        self.assertEqual(sum(ids.values()), 5)

    def census(self, tracks, zones=()):
        return self.sync.copper_census(Board(tracks, list(zones)), 'osc-octave-1')

    def test_unchanged_copper_is_no_change(self):
        a = self.census([Item('PCB_TRACK', uid='t1'), Item('PCB_VIA', uid='v1')], [Item(name='GND', uid='z1')])
        b = self.census([Item('PCB_VIA', uid='v1'), Item('PCB_TRACK', uid='t1')], [Item(name='GND', uid='z1')])
        self.assertEqual(self.sync.copper_change(a, b), {})

    def test_a_removed_and_an_added_track_are_detected_at_equal_counts(self):
        # review of e1b21029 item F: equal counts must not hide a swapped track, via, arc or zone
        for cls in ('PCB_TRACK', 'PCB_VIA', 'PCB_ARC'):
            a = self.census([Item(cls, uid='a')])
            b = self.census([Item(cls, uid='b')])
            change = self.sync.copper_change(a, b)
            self.assertNotIn('counts', change)
            self.assertEqual((len(change['removed']), len(change['added'])), (1, 1))
        moved = self.sync.copper_change(self.census([Item('PCB_TRACK', uid='a')]),
                                        self.census([Item('PCB_TRACK', uid='a', xy=(1, 0))]))
        self.assertIn('removed', moved)
        zone = self.sync.copper_change(self.census([], [Item(name='GND', uid='z')]),
                                       self.census([], [Item(name='GND', uid='z', xy=(1, 0))]))
        self.assertIn('removed', zone)

    def test_sync_refuses_before_saving_when_copper_drops(self):
        source = (ROOT / 'scripts/pcbgen/sync.py').read_text()
        guard = source.index("sync would drop or change copper")
        self.assertLess(source.index('copper_before=copper_census(board,board_id)'), guard)
        # DS-388 old: 'pcbnew.SaveBoard(str(path),board)'; new: the call prefix; reason: a fresh board now saves
        # without replacing a tracked project, so the call gains a third argument
        self.assertLess(guard, source.index('pcbnew.SaveBoard(str(path),board'))


if __name__ == '__main__':
    unittest.main()
