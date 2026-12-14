"""Slot and notch cut-outs (DS-340, DS-345): loader, placer, routing hash, export and adapter checks."""
import copy
import importlib
import json
import sys
import tempfile
import types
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

    def test_octave_adapter_definitions_refuse_slots(self):
        # octave_geometry.verify_geometry compares a sharp outline of gr_line edges only.
        with self.assertRaisesRegex(ValueError, 'octave adapter'):
            self.load(fixture(board_id='osc-octave-9', slots=slots(slot('s', (50, 60), (50, 65.5)))))
        self.assertIsNone(self.load(fixture(board_id='osc-octave-9')).slots)

    def test_web_to_a_rounded_corner_is_not_taken_from_the_sharp_polygon(self):
        # 2.0 mm from both sharp edges at the (5, 17) corner, but 1.79 mm from its r 3 fillet.
        near = slot('c', (7.75, 19.0), (7.75, 24.5))
        self.assertEqual(self.load(fixture(slots=slots(near))).slots['items'][0]['id'], 'c')
        with self.assertRaisesRegex(ValueError, 'c: .*rounded corner'):
            self.load(fixture(corner_radius_mm=3.0, slots=slots(near)))
        clear = slot('d', (10.75, 22.0), (10.75, 27.5))
        self.assertEqual(len(self.load(fixture(corner_radius_mm=3.0, slots=slots(clear))).slots['items']), 1)


class _Inert:
    """Any call or attribute of a stub KiCad object returns another inert object."""
    def __call__(self, *args, **kwargs):
        return _Inert()

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return _Inert()


class _StubKiCad(types.ModuleType):
    """Module-level KiCad names resolve to inert objects; no KiCad behaviour is exercised by these tests."""
    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return _Inert()


def import_without_kicad(name):
    """Import a pcbnew-using module for its pure functions; a stub pcbnew is used only when KiCad is absent."""
    try:
        import pcbnew  # noqa: F401
        return importlib.import_module(name)
    except ImportError:
        sys.modules['pcbnew'] = _StubKiCad('pcbnew')
        try:
            return importlib.import_module(name)
        finally:
            del sys.modules['pcbnew']


class PlacerTests(unittest.TestCase):
    def test_is_clear_keeps_courtyards_off_slots_and_notches_by_the_region_edge(self):
        place = import_without_kicad('scripts.pcbgen.place')
        from scripts.pcbgen.placement_geometry import Box
        tmp, path = write(fixture(slots=slots(NOTCH, slot('s', (50, 60), (50, 65.5)))))
        with tmp:
            definition = load_definition(path)
        region = place.Region('i', 'f', Box(5, 17, 96, 169), 'F.Cu', .5, .5)
        cases = {'across the slot': (Box(48, 61, 52, 63), False),
                 'inside the slot edge clearance': (Box(50.8, 61, 53, 63), False),
                 'beside the slot': (Box(51.3, 61, 53, 63), True),
                 'across the notch': (Box(5.6, 41, 8, 43), False),
                 'beside the notch': (Box(7.4, 41, 9, 43), True)}
        for name, (box, clear) in cases.items():
            with self.subTest(name):
                self.assertIs(place.is_clear(box, 'F.Cu', region, definition, []), clear)

    def test_slot_keepout_is_grown_by_half_a_millimetre_under_a_smaller_region_edge(self):
        # Addendum 11 T3 item 3 (DS-345 G3): with a 0.25 mm region edge a courtyard still keeps 0.5 mm from a slot
        place = import_without_kicad('scripts.pcbgen.place')
        from scripts.pcbgen.placement_geometry import Box
        self.assertEqual(place.SLOT_KEEPOUT_GROW_MM, 0.5)
        tmp, path = write(fixture(slots=slots(slot('s', (50, 60), (50, 65.5)))))
        with tmp:
            definition = load_definition(path)
        region = place.Region('i', 'f', Box(5, 17, 96, 169), 'F.Cu', .25, .25)
        self.assertIs(place.is_clear(Box(51.1, 61, 53, 63), 'F.Cu', region, definition, []), False)
        self.assertIs(place.is_clear(Box(51.3, 61, 53, 63), 'F.Cu', region, definition, []), True)



def shoelace(ring):
    return abs(sum(ring[i][0]*ring[(i+1) % len(ring)][1]-ring[(i+1) % len(ring)][0]*ring[i][1] for i in range(len(ring))))/2


class ExportTests(unittest.TestCase):
    def test_power_geometry_export_carries_the_cut_outs(self):
        epg = import_without_kicad('scripts.pcbgen.extract_power_geometry')
        from scripts.pcbgen.definition import outline_export
        self.assertIs(epg.outline_export, outline_export)
        tmp, path = write(fixture())
        with tmp:
            plain = load_definition(path)
        self.assertEqual(outline_export(plain), {'outline_mm': [[x+100, y+50] for x, y in plain.outline]})
        tmp, path = write(fixture(slots=slots(NOTCH, slot('s', (50, 60), (50, 65.5)))))
        with tmp:
            cut = load_definition(path)
        out = outline_export(cut, arc_steps=64)
        corner = (4-3.141592653589793)*.25
        notch = 1.88*5.5-corner/2
        self.assertAlmostEqual(shoelace(out['outline_mm']), 91*152-notch, delta=1e-3)
        self.assertEqual(len(out['cutouts_mm']), 1)
        self.assertAlmostEqual(shoelace(out['cutouts_mm'][0]), 1.5*5.5-corner, delta=1e-3)
        self.assertEqual(min(x for x, _ in out['cutouts_mm'][0]), 149.25)



class RoutingHashTests(unittest.TestCase):
    def test_slots_and_corner_radius_make_stored_routing_stale(self):
        import hashlib
        from scripts.pcbgen import route
        defs = {}
        for name, changes in (('plain', {}), ('slot', {'slots': slots(slot('s', (50, 60), (50, 65.5)))}),
                              ('other slot', {'slots': slots(slot('s', (50, 70), (50, 75.5)))}), ('rounded', {'corner_radius_mm': 2.0})):
            tmp, path = write(fixture(**changes))
            with tmp:
                defs[name] = load_definition(path)
        hashes = {name: route.routing_spec_hash(d) for name, d in defs.items()}
        self.assertEqual(len(set(hashes.values())), 4)
        plain = defs['plain']
        legacy = hashlib.sha256(json.dumps({'routing': plain.routing, 'outline': plain.outline, 'layers': plain.layers},
                                           sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        self.assertEqual(hashes['plain'], legacy)



class SyncEdgeTests(unittest.TestCase):
    def test_draw_edges_removes_stale_slot_loops_without_a_per_drawing_id_rebuild(self):
        from unittest.mock import patch
        sync = import_without_kicad('scripts.pcbgen.sync')
        from scripts.pcbgen.uuid_tools import stable_uuid
        tmp, path = write(fixture(slots=slots(slot('s', (50, 60), (50, 65.5)), slot('t', (30, 90), (30, 95.5)))))
        with tmp:
            definition = load_definition(path)
        bid = definition.board_id

        class Shape(_Inert):
            def __init__(self, uid):
                self.m_Uuid = types.SimpleNamespace(AsString=lambda: uid)

        current = [stable_uuid(bid, 'outline', str(i)) for i in range(4)] + [stable_uuid(bid, 'slot', str(i)) for i in range(16)]
        stale = [stable_uuid(bid, 'slot', str(i)) for i in range(16, 40)]
        foreign = [f'foreign-{i}' for i in range(200)]
        shapes = [Shape(u) for u in current + stale + foreign]
        removed = []
        # DS-399 (4). Old: the fake board recorded Remove. New: it records Delete and has no Remove. Reason: sync.discard()
        # frees removed items with BOARD.Delete since 19ce68f2 (KiCad 10.0.6 SWIG quirk); the stale set asserted below is unchanged.
        board = types.SimpleNamespace(GetDrawings=lambda: shapes, Delete=removed.append, Add=lambda s: None)
        calls = []

        def counted(*args):
            calls.append(args)
            return stable_uuid(*args)
        with patch.object(sync, 'stable_uuid', counted):
            self.assertEqual(sync.draw_edges(board, bid, definition, {}), (4, 16))
        self.assertEqual(sorted(s.m_Uuid.AsString() for s in removed), sorted(stale))
        # 1024 managed outline ids, 4096 managed slot ids and one per drawn segment; nothing per retained drawing.
        self.assertLessEqual(len(calls), 1024+4096+4+16)


if __name__ == '__main__':
    unittest.main()
