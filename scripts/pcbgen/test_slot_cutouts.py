"""Slot and notch cut-outs (DS-340, DS-345): loader, placer, routing hash, export and adapter checks."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.pcbgen.definition import load_definition

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT/'design/boards/fixture-route-dense.json'   # rectangle 5..96 x 17..169, no holes or keep-outs


def slots(*items, form='corner_fillet'):
    out = {'form': form, 'end_radius_mm': .5, 'min_web_mm': 2.0, 'straight_over_cable_mm': 1.0, 'items': list(items)}
    if form == 'corner_fillet':
        out.update(cable_thickness_mm=.3, cable_thickness_tolerance_mm=.05, end_flat_over_thickness_mm=.1)
    return out


def slot(i, start, end, cable=4.5):
    return {'id': i, 'kind': 'slot', 'start': list(start), 'end': list(end), 'width_mm': 1.5, 'cable_width_mm': cable}


NOTCH = {'id': 'n', 'kind': 'notch', 'start': [5.38 + .75, 40.0], 'end': [5.38 + .75, 45.5], 'width_mm': 1.5,
         'cable_width_mm': 4.5, 'open_side': '-x'}


def write(data):
    tmp = tempfile.TemporaryDirectory()
    path = Path(tmp.name)/f"{data['board_id']}.json"
    path.write_text(json.dumps(data))
    return tmp, path


def fixture(**changes):
    data = json.loads(FIXTURE.read_text())
    data.update(copy.deepcopy(changes))
    return data


class LoaderTests(unittest.TestCase):
    def load(self, data):
        tmp, path = write(data)
        with tmp:
            return load_definition(path)

    def test_sharp_outline_accepts_notch_and_slot(self):
        d = self.load(fixture(slots=slots(NOTCH, slot('s', (50, 60), (50, 65.5)))))
        self.assertEqual(len(d.slots['items']), 2)

    def test_notch_on_rounded_outline_is_rejected_by_the_loader(self):
        with self.assertRaisesRegex(ValueError, 'notch .*sharp corners'):
            self.load(fixture(corner_radius_mm=2.0, slots=slots(NOTCH)))


if __name__ == '__main__':
    unittest.main()
