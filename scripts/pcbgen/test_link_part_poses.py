"""DS-375: route 1 link-part pose files equal their pinned targets, and the O-board FH12 equal the gate's c6 fronts."""
import json
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import extract_link_part_poses as lp  # noqa: E402
from scripts.geometry.panel_frame import KICAD_OX, KICAD_OY  # noqa: E402

LIB = ROOT / 'footprints/kicad/zudo-osc-hole-field.pretty'


def courtyard_bbox(name, pose):
    """F.CrtYd box of a library footprint at a pose, panel frame; B.Cu mirrors y before the rotation (KiCad flip)."""
    mod = (LIB / f'{name}.kicad_mod').read_text()
    a = math.radians(pose['kicad_orientation_deg'])
    x0, y0 = pose['x_mm'] + KICAD_OX, pose['y_mm'] + KICAD_OY
    pts = []
    for m in re.finditer(r'\(fp_(?:line|rect)\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)'
                         r'(?:(?!\(fp_).)*?\(layer "F\.CrtYd"\)', mod, re.S):
        x1, y1, x2, y2 = map(float, m.groups())
        for x, y in ((x1, y1), (x2, y2)):
            y = -y if pose['side'] == 'B.Cu' else y
            pts.append((x0 + x * math.cos(a) + y * math.sin(a) - KICAD_OX, y0 - x * math.sin(a) + y * math.cos(a) - KICAD_OY))
    return [round(min(p[0] for p in pts), 3), round(min(p[1] for p in pts), 3),
            round(max(p[0] for p in pts), 3), round(max(p[1] for p in pts), 3)]


class LinkPartPoses(unittest.TestCase):
    def test_tracked_files_equal_the_pinned_targets(self):
        if not lp.DURABLE.exists():
            self.skipTest('durable targets not mounted')
        self.assertEqual(lp.main(['--check']), 0)

    def test_files_name_link_parts_only(self):
        for board_id, (_, pin, refs) in lp.BOARDS.items():
            doc = json.loads((ROOT / 'design/partition/retained-placement' / f'{board_id}.json').read_text())
            self.assertEqual(sorted(doc['poses']), sorted(refs))
            self.assertEqual(doc['source']['sha256'], pin)

    def test_o_board_fh12_equal_the_gate_c6_front(self):
        gate = json.loads((ROOT / 'design/stack/geometry/links/link-gate.json').read_text())
        fronts = {l['front_board']: l['geometry']['front_connector'] for l in gate['links'] if l['joint'] == 'O-K'}
        for n in (1, 3, 5):
            doc = json.loads((ROOT / f'design/partition/retained-placement/osc-octave-{n}.json').read_text())
            (ref, pose), = doc['poses'].items()
            self.assertEqual(courtyard_bbox('Hirose_FH12-8S-0.5SH_Horizontal', pose), fronts[f'O{n}'], ref)

    def test_el_sockets_equal_the_stack_candidate_sites(self):
        cand = json.loads((ROOT / 'design/stack/geometry/stack-candidate.json').read_text())['candidate']
        sites = [p['sites']['front'] for p in cand['pairs'] if p['id'].startswith('EL-P-E')]
        doc = json.loads((ROOT / 'design/partition/retained-placement/osc-stage-optical.json').read_text())
        got = sorted((p['x_mm'], p['y_mm'], p['side']) for p in doc['poses'].values())
        self.assertEqual(got, sorted((float(s['center'][0]), float(s['center'][1]), s['side']) for s in sites))


if __name__ == '__main__':
    unittest.main()
