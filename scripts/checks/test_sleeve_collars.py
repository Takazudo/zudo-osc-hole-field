"""Addendum 11 T5 (DS-405 (1)): every sleeve collar zone on K, JL, JR and P contains its ruled keep-out circle with at
most 0.01 mm excess, on each face, and the fixings verdict agrees with the board DRC for that zone."""
import json
import math
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOARDS = {'K': ('osc-core', 'boards/osc-core/osc-core.kicad_pcb'),
          'JL': ('osc-jack-left', 'boards/osc-jack-left/osc-jack-left.kicad_pcb'),
          'JR': ('osc-jack-right', 'boards/osc-jack-right/osc-jack-right.kicad_pcb'),
          'P': ('osc-control', 'boards/osc-control/osc-control-layout.kicad_pcb')}
OFFSET = (100.0, 50.0)  # board frame = panel frame + (100, 50)
EXCESS_MM = 0.01
FLOAT_MM = 1e-9  # partition35 rounds each vertex away from the centre onto KiCad's 1 nm grid
RECORD = 'scripts/stack/studies/a11_t5_k/records/ds405-collars.json'


def zones(text, board_id):
    out = {}
    for m in re.finditer(r'\(name "pcbgen:%s:keepout:(COLLAR-[^"]+):([FB]\.Cu)"\)' % re.escape(board_id), text):
        start = text.index('(pts', m.end())
        end = text.index(')\n', text.index('\t\t\t)', start))
        pts = [(float(a), float(b)) for a, b in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', text[start:end])]
        out[(m.group(1), m.group(2))] = pts
    return out


def edge_dist(c, a, b):
    return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / math.dist(a, b)


class SleeveCollars(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sites = json.loads((ROOT / 'design/stack/fixings/fixing-sites.json').read_text())
        cls.sleeves = [f for f in sites['fixings'] if f['active'] and f['kind'] == 'sleeve added']

    def test_each_zone_contains_its_ruled_circle(self):
        checked = 0
        for key, (bid, path) in BOARDS.items():
            got = zones((ROOT / path).read_text(), bid)
            for f in self.sleeves:
                if key not in f['boards']:
                    continue
                r = f['keepout_radius_mm'][key]
                c = (f['xy'][0] + OFFSET[0], f['xy'][1] + OFFSET[1])
                for face in ('F.Cu', 'B.Cu'):
                    pts = got[(f'COLLAR-{key}-{f["id"]}', face)]
                    self.assertGreaterEqual(len(pts), 64, (key, f['id'], face))
                    inner = min(edge_dist(c, a, b) for a, b in zip(pts, pts[1:] + pts[:1]))
                    outer = max(math.dist(c, p) for p in pts)
                    self.assertGreaterEqual(inner, r - FLOAT_MM, (key, f['id'], face))
                    self.assertLessEqual(outer - r, EXCESS_MM, (key, f['id'], face))
                    checked += 1
        self.assertEqual(checked, 2 * sum(len([b for b in f['boards'] if b in BOARDS]) for f in self.sleeves))

    def test_fixings_verdict_agrees_with_the_board_drc(self):
        doc = json.loads((ROOT / RECORD).read_text())
        want = {(k, f['id'], face) for f in self.sleeves for k in f['boards'] if k in BOARDS for face in ('F.Cu', 'B.Cu')}
        self.assertEqual({(r['board'], r['sleeve'], r['face']) for r in doc['rows']}, want)
        for r in doc['rows']:
            self.assertTrue(r['agree'], r)
        self.assertEqual(doc['counts']['drc_errors_in_sleeve_zones'], 0)


if __name__ == '__main__':
    unittest.main()
