"""DS-376 (2): P's definition zones come from design/partition/control-layout/osc-control.json and lie inside the P
outline that design/partition/partition-input.json owns; only the six POWER-* terminal reservations admit their land."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen.definition import load_definition  # noqa: E402

DEFINITION = ROOT / 'design/boards/osc-control.json'
LAYOUT = ROOT / 'design/partition/control-layout/osc-control.json'
INPUT = ROOT / 'design/partition/partition-input.json'
# DS-391 (2), DS-393 (1). Old: POWER-+12V-142-179, POWER--12V-159-179, POWER-+5V-176-179, POWER-AGND-193-179,
# POWER-AGND-210-179, POWER-AGND-227-179. New: the ids of the same six reservations on the T4 lands. Reason: P's lands
# move to y 175 (DS-32) and AGND2/AGND3 to x 98.5/110 (ST-04 item 6); each id names its land.
TERMINALS = {'POWER-+12V-142-175', 'POWER--12V-159-175', 'POWER-+5V-176-175', 'POWER-AGND-193-175',
             'POWER-AGND-98.5-175', 'POWER-AGND-110-175'}


def on_segment(p, a, b, eps=1e-9):
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return abs(cross) <= eps and min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps \
        and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps


def inside_or_on(p, poly):
    n = len(poly)
    if any(on_segment(p, poly[i], poly[(i + 1) % n]) for i in range(n)):
        return True
    hit = False
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def samples(polygon, step=0.25):
    xs, ys = [q[0] for q in polygon], [q[1] for q in polygon]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    nx, ny = max(1, round((x1 - x0) / step)), max(1, round((y1 - y0) / step))
    return [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny) for i in range(nx + 1) for j in range(ny + 1)]


class PZones(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.defn = json.loads(DEFINITION.read_text())
        cls.layout = json.loads(LAYOUT.read_text())
        cls.outline = [tuple(p) for p in json.loads(INPUT.read_text())['boards']['P']['outline']]

    def test_definition_loads(self):
        load_definition(DEFINITION)

    def test_outline_is_the_partition_input_outline(self):
        self.assertEqual([tuple(p) for p in self.defn['outline']], self.outline)

    def test_zones_are_the_control_layout_zones(self):
        own = {k['id']: k['polygon'] for k in self.layout['keepouts'] if not k['id'].startswith(('COLLAR-', 'PASSAGE-'))}
        got = {k['id']: k['polygon'] for k in self.defn['keepouts'] if not k['id'].startswith('COLLAR-')}
        self.assertEqual(got, own)
        self.assertNotIn('load-power', {k['id'] for k in self.defn['keepouts']})

    def test_every_zone_lies_inside_the_p_outline(self):
        for k in self.defn['keepouts']:
            with self.subTest(k['id']):
                self.assertEqual([p for p in samples(k['polygon']) if not inside_or_on(p, self.outline)], [])

    def test_only_the_terminal_reservations_admit_their_land(self):
        allowed = {k['id']: k['allow'] for k in self.defn['keepouts'] if 'allow' in k}
        self.assertEqual(allowed, {i: ['vias', 'pads', 'footprints'] for i in TERMINALS})

    def test_outside_point_is_rejected(self):
        self.assertFalse(inside_or_on((150.0, 170.0), self.outline))
        self.assertFalse(inside_or_on((10.0, 190.0), self.outline))
        self.assertTrue(inside_or_on((150.0, 171.0), self.outline))
        self.assertTrue(inside_or_on((10.0, 195.0), self.outline))


if __name__ == '__main__':
    unittest.main()
