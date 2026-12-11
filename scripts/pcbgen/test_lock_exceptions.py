"""DS-355: the recorded lock exceptions, without KiCad."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.pcbgen import lock_exceptions as le  # noqa: E402
from scripts.pcbgen.definition import load_definition, load_lock, selected_hardware  # noqa: E402

OSC_BOARDS = {'osc-control', 'osc-core', 'osc-jack-left', 'osc-jack-right', 'osc-stage-optical'} | {
    'osc-octave-%d' % n for n in range(1, 6)}

LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'


class LockExceptions(unittest.TestCase):
    def test_tracked_list_is_sw201_sw401_rotation_and_ds365_fields_only(self):
        # Old value: two DS-355 rotation rows plus two DS-363 domain rows (owner pending). New value: the rotation rows
        # plus domain, component, depth, group and kind for SW201 and SW401, citing DS-365. Reason: owner decision DS-365.
        rows = le.load()
        want = []
        for ref in ('SW201', 'SW401'):
            want += [(ref, 'assembly_group', 'rear', 'P', 'DS-365', 'osc-control'),
                     (ref, 'assembly_pcb_z_mm', -29, -11.8, 'DS-365', 'osc-control'),
                     (ref, 'component', 'alps-srbv160803', 'dailywell-2ms3', 'DS-365', 'osc-control'),
                     (ref, 'domain', 'O', 'P', 'DS-365', 'osc-control'),
                     (ref, 'kind', 'octave', 'switch', 'DS-365', 'osc-control'),
                     (ref, 'rot_deg', 180, 0, 'DS-355', 'osc-control')]
        self.assertEqual(sorted((e['ref'], e['field'], e['lock_value'], e['value'], e['decision'], e['board_id']) for e in rows), want)
        self.assertFalse(any('pending' in e.get('status', '') for e in rows))

    def test_lock_is_byte_equal(self):
        self.assertEqual(hashlib.sha256(le.LOCK.read_bytes()).hexdigest(), LOCK_SHA)

    def write(self, d, mutate):
        data = json.loads(le.PATH.read_text())
        mutate(data)
        p = Path(d) / 'x.json'
        p.write_text(json.dumps(data))
        return p

    def test_rejects_other_reference_field_or_stale_lock(self):
        cases = [lambda d: d['exceptions'][0].update(ref='SW202'),
                 lambda d: d['exceptions'][0].update(field='x_mm'),
                 lambda d: d['exceptions'][0].update(field='hole_d_mm'),
                 lambda d: d['exceptions'][0].update(field='assembly_pcb_z_mm'),
                 lambda d: d['exceptions'][0].update(lock_value=90),
                 lambda d: d['exceptions'][0].update(decision='DS-300'),
                 lambda d: d['exceptions'].append(dict(d['exceptions'][0])),
                 lambda d: d.update(lock_sha256='0' * 64)]
        for mutate in cases:
            with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
                le.load(self.write(d, mutate))

    def test_apply_only_on_the_named_board(self):
        rows = [{'uid': 'C:O2.OCT', 'ref': 'SW201', 'rot_deg': 180, 'domain': 'O', 'x_mm': 31.5}, {'uid': 'C:X', 'ref': 'R1', 'rot_deg': 180}]
        ex = le.load()
        got = le.apply('osc-control', rows, ex)
        self.assertEqual((got[0]['rot_deg'], got[0]['domain']), (0, 'P'))
        self.assertEqual(got[0]['x_mm'], 31.5)
        # Old value ['DS-355', 'DS-363']; new value ['DS-355', 'DS-365'] (owner decision DS-365 replaces the pending row).
        self.assertEqual(got[0]['lock_exception'], ['DS-355', 'DS-365'])
        self.assertEqual(got[1], rows[1])
        self.assertEqual(le.apply('osc-octave-2', rows, ex), rows)
        self.assertEqual(rows[0]['rot_deg'], 180)

    def test_tracked_boards_select_unchanged_rows_today(self):
        lock = load_lock(le.LOCK)
        # review of e1b21029 item E: was `except Exception: continue` around load_definition, which let this test pass
        # while checking nothing; every tracked definition must load, and the ten osc boards must be among them
        loaded = []
        for path in sorted((ROOT / 'design/boards').glob('*.json')):
            d = load_definition(path)
            loaded.append(d.board_id)
            for row in selected_hardware(d, lock):
                if 'lock_exception' in row:
                    self.assertEqual(d.board_id, 'osc-control')
                    self.assertIn(row['ref'], ('SW201', 'SW401'))
                else:
                    self.assertEqual(row, lock[row['uid']])
        self.assertLessEqual(OSC_BOARDS, set(loaded))

    def test_board_exceptions_use_the_given_lock_and_spare_other_boards(self):
        lock = load_lock(le.LOCK)
        with tempfile.TemporaryDirectory() as d:
            stale = self.write(d, lambda x: x.update(lock_sha256='0' * 64))
            self.assertEqual(le.for_board('osc-octave-1', lock, stale), [])
            with self.assertRaises(ValueError):
                le.for_board('osc-control', lock, stale)
        # Old value 2; new value 4: the DS-363 domain rows join the DS-355 rotation rows (FA stage 1b step 3).
        self.assertEqual(len(le.for_board('osc-control', lock)), 12)  # 4 -> 12: DS-365 adds component, depth, group and kind rows
        uid = next(e['uid'] for e in le.load() if e['ref'] == 'SW201')
        other = {**lock, uid: {**lock[uid], 'rot_deg': 90}}
        with self.assertRaises(ValueError):
            le.for_board('osc-control', other)
        with tempfile.TemporaryDirectory() as d:
            stale = self.write(d, lambda x: x.update(lock_sha256='0' * 64))
            # review of e1b21029 item E: was `except Exception: continue` around load_definition (see above)
            loaded = []
            for path in sorted((ROOT / 'design/boards').glob('*.json')):
                defin = load_definition(path)
                loaded.append(defin.board_id)
                if defin.board_id == 'osc-control':
                    with self.assertRaises(ValueError):
                        selected_hardware(defin, lock, stale)
                else:
                    self.assertEqual(selected_hardware(defin, lock, stale), selected_hardware(defin, lock))
            self.assertLessEqual(OSC_BOARDS, set(loaded))


if __name__ == '__main__':
    unittest.main()
