"""FA stage 1c: the retained copper strip selects exactly its listed kinds and frees items through discard()."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import strip_retained_copper as s  # noqa: E402


class Item:
    def __init__(self, cls, name=''): self.cls, self.name = cls, name
    def GetClass(self): return self.cls
    def GetZoneName(self): return self.name


class Board:
    def __init__(self, tracks, zones): self.tracks, self.zones, self.deleted = tracks, zones, []
    def GetTracks(self): return list(self.tracks)
    def Zones(self): return list(self.zones)


class Strip(unittest.TestCase):
    def test_tracked_spec_rows(self):
        spec = s.load_spec()
        self.assertEqual(sorted(spec), ['osc-core', 'osc-jack-left', 'osc-jack-right'])
        self.assertEqual(spec['osc-core']['zone_prefixes'], ['pcbgen:osc-core:neckdown', 'pcbgen:osc-core:pour:'])
        self.assertEqual(spec['osc-jack-left']['zone_prefixes'], [])

    def test_only_listed_kinds_are_removed_through_discard(self):
        t, v = Item('PCB_TRACK'), Item('PCB_VIA')
        keep = Item('ZONE', 'pcbgen:osc-core:keepout:COLLAR-K-SUP-2:F.Cu')
        neck, pour = Item('ZONE', 'pcbgen:osc-core:neckdown:a'), Item('ZONE', 'pcbgen:osc-core:pour:agnd_plane')
        board = Board([t, v], [keep, neck, pour])
        row = {'tracks': True, 'vias': True, 'zone_prefixes': ['pcbgen:osc-core:neckdown', 'pcbgen:osc-core:pour:']}
        counts = s.strip(board, row, None, lambda b, i: b.deleted.append(i))
        self.assertEqual(counts, {'tracks': 1, 'vias': 1, 'zones': 2})
        self.assertEqual(board.deleted, [t, v, neck, pour])
        row = {'tracks': True, 'vias': False, 'zone_prefixes': []}
        self.assertEqual(s.selected([('track', t), ('track', v), ('zone', neck)], row,
                                    lambda i: i.cls == 'PCB_VIA', lambda z: z.name), ([t], [], []))

    def test_tool_never_calls_board_remove(self):
        self.assertNotIn('.Remove(', (ROOT / 'scripts/pcbgen/strip_retained_copper.py').read_text())


if __name__ == '__main__':
    unittest.main()
